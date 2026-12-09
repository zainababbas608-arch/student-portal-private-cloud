import os
import time

from locust import HttpUser, between, task

# Seed this account once before the test (see docs/checklist.md):
#   POST /register {"name":"Load Test","email":"loadtest@example.com","password":"..."}
EMAIL = os.getenv("PORTAL_EMAIL", "loadtest@example.com")
PASSWORD = os.getenv("PORTAL_PASSWORD", "loadtest-pass-123")


class StudentPortalUser(HttpUser):
    """Authenticated mix: every protected task carries a session bearer token."""

    wait_time = between(1, 3)

    def on_start(self):
        self.headers = {}
        self.application_id = None
        # bcrypt verification is deliberately expensive, so a cold start of many
        # users can briefly queue. Retry before declaring the session broken.
        for attempt in range(3):
            response = self.client.post(
                "/login",
                json={"email": EMAIL, "password": PASSWORD},
                name="/login",
            )
            if response.status_code == 200:
                self.headers = {"Authorization": f"Bearer {response.json()['token']}"}
                break
            time.sleep(2 * (attempt + 1))

        response = self.client.get("/applications", headers=self.headers, name="/applications")
        if response.ok and response.json():
            self.application_id = response.json()[0]["id"]

    @task(5)
    def health(self):
        self.client.get("/health")

    @task(3)
    def list_applications(self):
        self.client.get("/applications", headers=self.headers, name="/applications")

    @task(2)
    def instance(self):
        self.client.get("/instance")

    @task(1)
    def application_status(self):
        if self.application_id:
            self.client.get(
                f"/status/{self.application_id}",
                headers=self.headers,
                name="/status/[id]",
            )
