# src/deploy.py
import os
import sys
import logging
import docker
from google.cloud import run_v2
from google.auth import default
from google.auth.transport.requests import Request

logging.basicConfig(level=logging.INFO, handlers=[logging.StreamHandler(sys.stdout)])
logger = logging.getLogger(__name__)

def deploy():
    project = os.getenv("GCP_PROJECT_ID")
    region = os.getenv("GCP_REGION", "us-central1")
    service = os.getenv("GCP_SERVICE_NAME", "ai-agent-app")
    image = f"gcr.io/{project}/{service}:latest"

    # Build & Push
    client = docker.from_env()
    client.images.build(path="./cloned_repo", tag=image)
    client.api.push(image)
    logger.info(f"Pushed {image}")

    # Deploy
    creds, _ = default()
    creds.refresh(Request())
    client = run_v2.ServicesClient(credentials=creds)
    parent = f"projects/{project}/locations/{region}"
    service_obj = run_v2.Service(
        name=f"{parent}/services/{service}",
        template=run_v2.RevisionTemplate(containers=[run_v2.Container(image=image)])
    )
    op = client.update_service(
        run_v2.UpdateServiceRequest(service=service_obj, update_mask={"paths": "template.containers.image"})
    )
    op.result()
    logger.info(f"Deployed: https://{region}-{project}.cloud.run")

if __name__ == "__main__":
    deploy()