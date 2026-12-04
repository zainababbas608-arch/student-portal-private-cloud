from locust import HttpUser, task, between


class StudentPortalUser(HttpUser):
    wait_time = between(1, 3)

    @task(5)
    def health(self):
        self.client.get("/health")

    @task(3)
    def list_applications(self):
        self.client.get("/applications")

    @task(2)
    def instance(self):
        self.client.get("/instance")

    @task(1)
    def application_status(self):
        self.client.get("/status/1", name="/status/[id]")