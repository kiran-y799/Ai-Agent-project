# src/ai_agent.py
import os
import shutil
import logging
import yaml
from git import Repo
import docker
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import subprocess
import sys
from datetime import datetime

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler("ai_agent.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class AIAgent:
    def __init__(self, repo_url, test_path='./tests/generated_tests.py'):
        self.repo_url = repo_url
        self.repo_path = './cloned_repo'
        self.test_path = test_path
        self.docker_client = docker.from_env()

        # Load config
        self.config = {}
        if os.path.exists('config.yaml'):
            with open('config.yaml', 'r') as f:
                self.config = yaml.safe_load(f) or {}

        # Load AI model
        model_name = "Salesforce/codet5-base"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)

    def clone_repo(self):
        if os.path.exists(self.repo_path):
            shutil.rmtree(self.repo_path)
        Repo.clone_from(self.repo_url, self.repo_path)
        logger.info(f"Cloned {self.repo_url}")

    def get_code_diff(self):
        repo = Repo(self.repo_path)
        try:
            diff = repo.git.diff('HEAD~1', 'HEAD')
            return diff
        except:
            logger.warning("No previous commit")
            return ""

    def generate_tests(self, code_diff):
        if not code_diff.strip():
            return ""
        prompt = f"Generate pytest tests for this change:\n\n{code_diff}"
        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        outputs = self.model.generate(inputs.input_ids, max_length=512, num_beams=4)
        test_code = self.tokenizer.decode(outputs[0], skip_special_tokens=True)

        os.makedirs(os.path.dirname(self.test_path), exist_ok=True)
        with open(self.test_path, 'w') as f:
            f.write(test_code)
        logger.info(f"Tests saved to {self.test_path}")
        return test_code

    def run_tests(self):
        if not os.path.exists(self.test_path):
            return False, "No test file"

        self.docker_client.images.build(path='.', tag='test-env', dockerfile='Dockerfile')
        container = self.docker_client.containers.run(
            image='test-env',
            command=f'pytest {self.test_path} -vv',
            volumes={os.path.abspath('.'): {'bind': '/app', 'mode': 'rw'}},
            working_dir='/app',
            detach=True,
            remove=True
        )
        logs = container.logs().decode('utf-8')
        result = container.wait()
        success = result['StatusCode'] == 0
        return success, logs

    def suggest_fixes(self, test_logs):
        prompt = f"These tests failed. Suggest fixes:\n\n{test_logs}"
        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        outputs = self.model.generate(inputs.input_ids, max_length=512, num_beams=4)
        return self.tokenizer.decode(outputs[0], skip_special_tokens=True)

if __name__ == "__main__":
    repo_url = os.getenv('REPO_URL', 'https://github.com/pallets/flask.git')
    print(f"\nAI Agent → {repo_url}\n{'='*60}")

    agent = AIAgent(repo_url)

    try:
        agent.clone_repo()
        diff = agent.get_code_diff()

        if diff:
            agent.generate_tests(diff)
            success, logs = agent.run_tests()

            if not success:
                fixes = agent.suggest_fixes(logs)
                subprocess.run([sys.executable, "src/notify.py", "False", logs, fixes], check=False)
            else:
                subprocess.run([sys.executable, "src/notify.py", "True"], check=False)
                subprocess.run([sys.executable, "src/deploy.py"], check=False)
        else:
            print("No changes detected.")
            subprocess.run([sys.executable, "src/notify.py", "True"], check=False)

    except Exception as e:
        logger.critical(f"Crash: {e}")
        subprocess.run([sys.executable, "src/notify.py", "False", str(e)], check=False)