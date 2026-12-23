
import os

from locust import HttpUser, between, task


class GatewayUser(HttpUser):
    wait_time = between(0.1, 0.5)

    def on_start(self):
        self.api_key = os.getenv("TEST_API_KEY")

    @task
    def get_quote(self):
        self.client.get(
            "/v1/quote",
            headers={
                "X-API-Key": self.api_key
            },
            name="/v1/quote"
        )
