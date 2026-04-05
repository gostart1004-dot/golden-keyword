import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    def __init__(self):
        self.customer_id = os.getenv("NAVER_AD_CUSTOMER_ID", "")
        self.access_license = os.getenv("NAVER_AD_ACCESS_LICENSE", "")
        self.secret_key = os.getenv("NAVER_AD_SECRET_KEY", "")
        self.base_url = "https://api.naver.com"

    def is_api_configured(self):
        return all([self.customer_id, self.access_license, self.secret_key])
