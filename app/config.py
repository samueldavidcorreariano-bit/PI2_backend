from pydantic_settings import BaseSettings, SettingsConfigDict

# configuracion para las variables de entorno
class Settings(BaseSettings):
    database_url: str
    supabase_jwt_secret: str = ""
    supabase_url: str
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

