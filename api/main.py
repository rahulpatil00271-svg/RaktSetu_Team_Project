import os, secrets, smtplib, hashlib, hmac, time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from threading import Lock
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import create_engine, String, Integer, Boolean, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

DATABASE_URL=os.getenv("DATABASE_URL","sqlite:///./raktasetu_auth.db")
if DATABASE_URL.startswith("postgres://"): DATABASE_URL=DATABASE_URL.replace("postgres://","postgresql://",1)
engine=create_engine(DATABASE_URL,connect_args={"check_same_thread":False} if DATABASE_URL.startswith("sqlite") else {},pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine,expire_on_commit=False)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="web_users"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    name:Mapped[str]=mapped_column(String(120))
    email:Mapped[str]=mapped_column(String(255),unique=True,index=True)
    password_hash:Mapped[str]=mapped_column(String(255))
    role:Mapped[str]=mapped_column(String(20),default="donor")
    verified:Mapped[bool]=mapped_column(Boolean,default=False)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
Base.metadata.create_all(engine)
app=FastAPI(title="Raktasetu Auth API",version="1.0.0")
origins=[x.strip() for x in os.getenv("FRONTEND_ORIGINS","https://rahulpatil00271-svg.github.io").split(",") if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=True,allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"])
secret=os.getenv("APP_SECRET","")
serializer=URLSafeTimedSerializer(secret or "development-only-change-this-secret",salt="raktasetu-session")
otp_store={}; attempts={}; lock=Lock()
def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def hash_pw(p): return hashlib.pbkdf2_hmac("sha256",p.encode(),os.getenv("PASSWORD_PEPPER","").encode(),310000).hex()
def send_otp(email,code):
    host=os.getenv("SMTP_HOST","smtp.gmail.com"); port=int(os.getenv("SMTP_PORT","587")); user=os.getenv("SMTP_USER",""); password=os.getenv("SMTP_APP_PASSWORD","")
    if not user or not password: raise HTTPException(503,"Email verification is not configured yet. Ask the site administrator to configure Gmail SMTP.")
    msg=EmailMessage(); msg["Subject"]="Your Raktasetu verification code"; msg["From"]=user; msg["To"]=email
    msg.set_content(f"Your Raktasetu verification code is {code}. It expires in 10 minutes. Do not share this code. If you did not request it, ignore this email.")
    with smtplib.SMTP(host,port,timeout=15) as server:
        server.starttls(); server.login(user,password); server.send_message(msg)
class SendCode(BaseModel): email:EmailStr
class Register(BaseModel):
    name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=10,max_length=128); role:str="donor"; otp:str=Field(min_length=6,max_length=6)
class Login(BaseModel): email:EmailStr; password:str
security=HTTPBearer(auto_error=False)
def current_user(creds:Optional[HTTPAuthorizationCredentials]=Depends(security),s:Session=Depends(db)):
    if not creds: raise HTTPException(401,"Please sign in.")
    try: data=serializer.loads(creds.credentials,max_age=60*60*24*7)
    except (BadSignature,SignatureExpired): raise HTTPException(401,"Session expired. Please sign in again.")
    user=s.get(User,int(data.get("uid",0)))
    if not user or not user.verified: raise HTTPException(401,"Account not found or not verified.")
    return user
@app.get("/health")
def health(): return {"status":"ok","service":"raktasetu-auth"}
@app.post("/auth/send-otp")
def send_code(payload:SendCode):
    email=str(payload.email).lower().strip(); now=time.time()
    with lock:
        history=attempts.get(email,[])
        history=[t for t in history if now-t<3600]
        if len(history)>=5: raise HTTPException(429,"Too many codes requested. Try again in an hour.")
        if history and now-history[-1]<60: raise HTTPException(429,"Please wait 60 seconds before requesting another code.")
        code=f"{secrets.randbelow(1000000):06d}"
        otp_store[email]={"digest":hashlib.sha256(code.encode()).hexdigest(),"expires":now+600,"tries":0}
        attempts[email]=history+[now]
    try: send_otp(email,code)
    except Exception:
        with lock: otp_store.pop(email,None)
        raise
    return {"message":"Verification code sent. Check your inbox and spam folder.","expires_in":600,"resend_after":60}
@app.post("/auth/register")
def register(payload:Register,s:Session=Depends(db)):
    email=str(payload.email).lower().strip()
    if payload.role not in {"donor","patient"}: raise HTTPException(400,"Choose donor or patient.")
    with lock:
        record=otp_store.get(email)
        if not record or record["expires"]<time.time(): raise HTTPException(400,"Code expired. Request a new one.")
        record["tries"]+=1
        if record["tries"]>5: otp_store.pop(email,None); raise HTTPException(429,"Too many incorrect attempts. Request a new code.")
        if not hmac.compare_digest(record["digest"],hashlib.sha256(payload.otp.encode()).hexdigest()): raise HTTPException(400,"Incorrect verification code.")
        otp_store.pop(email,None)
    if s.scalar(select(User).where(User.email==email)): raise HTTPException(409,"An account with this email already exists.")
    user=User(name=payload.name.strip(),email=email,password_hash=hash_pw(payload.password),role=payload.role,verified=True)
    s.add(user); s.commit(); s.refresh(user)
    token=serializer.dumps({"uid":user.id})
    return {"message":"Account created and email verified.","token":token,"user":{"id":user.id,"name":user.name,"email":user.email,"role":user.role}}
@app.post("/auth/login")
def login(payload:Login,s:Session=Depends(db)):
    email=str(payload.email).lower().strip(); user=s.scalar(select(User).where(User.email==email))
    if not user or not hmac.compare_digest(user.password_hash,hash_pw(payload.password)): raise HTTPException(401,"Email or password is incorrect.")
    if not user.verified: raise HTTPException(403,"Please verify your email first.")
    return {"token":serializer.dumps({"uid":user.id}),"user":{"id":user.id,"name":user.name,"email":user.email,"role":user.role}}
@app.get("/auth/me")
def me(user:User=Depends(current_user)): return {"id":user.id,"name":user.name,"email":user.email,"role":user.role}
