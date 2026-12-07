import os


class Settings:
    database_url = os.environ.get(
        "DATABASE_URL", "postgresql://library:changeme@localhost:5432/georgii_valiaikin"
    )
    db_schema = os.environ.get("DB_SCHEMA", "georgii_valiaikin")
    db_pool_size = int(os.environ.get("DB_POOL_SIZE", "10"))
    secret_key = os.environ.get("SECRET_KEY", "changeme")
    # объектное хранилище для файлов книг (ДЗ 3)
    s3_endpoint = os.environ.get("S3_ENDPOINT", "localhost:29000")
    s3_public_endpoint = os.environ.get("S3_PUBLIC_ENDPOINT", "localhost:29000")
    s3_access_key = os.environ.get("S3_ACCESS_KEY", "library")
    s3_secret_key = os.environ.get("S3_SECRET_KEY", "changeme123")
    s3_bucket = os.environ.get("S3_BUCKET", "georgii-valiaikin-files")


settings = Settings()
