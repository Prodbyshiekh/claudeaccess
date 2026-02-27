from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base
from config import DATABASE_URI
from datetime import datetime

Base = declarative_base()

class TokenDiscovery(Base):
    __tablename__ = 'token_discovery'

    id = Column(Integer, primary_key=True)
    pair_address = Column(String, nullable=False)
    price_usd = Column(Float)
    liquidity_usd = Column(Float)
    volume_24h_usd = Column(Float)
    pair_created_at = Column(DateTime)
    holder_count = Column(Integer)
    is_pumpfun = Column(Boolean, default=False)
    cluster_risk_score = Column(Float, default=0.0)
    safety_flag = Column(Boolean, default=False)
    audit_result = Column(String, default="UNKNOWN")
    moni_score = Column(Float, default=0.0)
    social_links_valid = Column(Boolean, default=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

engine = create_engine(DATABASE_URI)
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)

def store_discovered_token(pair_data, is_pumpfun=False, cluster_risk_score=0.0, safety_flag=False, audit_result="UNKNOWN", moni_score=0.0, social_links_valid=False):
    session = SessionLocal()
    try:
        data = TokenDiscovery(
            pair_address=pair_data["pairAddress"],
            price_usd=float(pair_data["priceUsd"]),
            liquidity_usd=float(pair_data["liquidity"]["usd"]),
            volume_24h_usd=float(pair_data["volume"]["h24"]),
            pair_created_at=datetime.fromtimestamp(pair_data["pairCreatedAt"] / 1000),
            holder_count=int(pair_data.get("holders", 0)),
            is_pumpfun=is_pumpfun,
            cluster_risk_score=cluster_risk_score,
            safety_flag=safety_flag,
            audit_result=audit_result,
            moni_score=moni_score,
            social_links_valid=social_links_valid
        )
        session.add(data)
        session.commit()
    except Exception as e:
        print(f"Error storing token data for {pair_data['pairAddress']}: {e}")
        session.rollback()
    finally:
        session.close()