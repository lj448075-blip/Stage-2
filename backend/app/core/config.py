from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "文契风控 API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Database
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "wenqi"
    POSTGRES_PASSWORD: str = "wenqi_secret"
    POSTGRES_DB: str = "wenqi_fengkong"
    DATABASE_URL: str | None = None

    @property
    def db_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # Redis
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0

    # JWT
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    FRONTEND_URL: str = "http://localhost:8080"
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:8080", "http://localhost"]

    # File Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 50

    # OCR
    OCR_ENABLED: bool = True
    OCR_SCANNED_PDF_THRESHOLD: int = 50  # avg chars/page below this → treat as scanned
    OCR_TIMEOUT_SECONDS: int = 120
    OCR_MAX_RETRIES: int = 2

    # Dify
    DIFY_API_BASE_URL: str = "http://dify:5001/v1"
    DIFY_API_KEY: str = ""
    DIFY_API_MODE: str = "workflow"  # "workflow" or "chat"
    DIFY_MODEL: str = "gpt-3.5-turbo"

    # Alipay Sandbox
    ALIPAY_APP_ID: str = ""
    ALIPAY_GATEWAY: str = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
    ALIPAY_PRIVATE_KEY: str = ""
    ALIPAY_PUBLIC_KEY: str = ""
    ALIPAY_NOTIFY_URL: str = ""
    ALIPAY_SELLER_ID: str = ""
    # 扫码支付模式: 0=二维码+登录(默认), 1=仅二维码, 2=仅登录框, 3=二维码居中
    ALIPAY_QR_PAY_MODE: int = 0

    # External
    EXTERNAL_BASE_URL: str = ""  # 外部可访问地址，为空时回退到 FRONTEND_URL

    # SMS (Alibaba Cloud Dypnsapi)
    ALIBABA_ACCESS_KEY_ID: str = ""
    ALIBABA_ACCESS_KEY_SECRET: str = ""
    SMS_SIGN_NAME: str = "速通互联验证码"
    SMS_TEMPLATE_CODE: str = "100001"
    SMS_CODE_EXPIRE_SECONDS: int = 300  # 验证码有效期 5 分钟
    SMS_CODE_RESEND_SECONDS: int = 60   # 重发间隔 60 秒

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
