# SmallWorld assessment

A small Django REST API that takes an email and a message, queues the work with Celery and Redis, and lets the person who submitted it check the status. Every endpoint needs a token, and a task can only be read by the user who submitted it.

Stack: Django 5.2, Django REST Framework, Celery, Redis, Docker Compose, GitHub Actions, Terraform.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/api/token/` | Exchange a username and password for a token |
| POST | `/api/process/` | Validate an email and message, queue the task, return a task ID |
| GET | `/api/status/<task_id>/` | Return the status and result of your own task |

Requests to the last two need the header `Authorization: Token <token>`.

## Run it

You need Docker Desktop.

```bash
cp .env.example .env
```

Open `.env` and set `SECRET_KEY` to a long random value. Then:

```bash
docker compose up --build
```

This starts three services: the API (gunicorn), a Celery worker and Redis. In a second terminal, create a user and try the API:

```bash
docker compose exec api python manage.py createsuperuser
curl -X POST http://127.0.0.1:8000/api/token/ -d "username=<user>&password=<password>"
curl -X POST http://127.0.0.1:8000/api/process/ -H "Authorization: Token <token>" -d "email=a@b.com&message=hello world"
curl http://127.0.0.1:8000/api/status/<task_id>/ -H "Authorization: Token <token>"
```

The status is `PENDING` or `STARTED` for the first few seconds, then `SUCCESS` with a result. The task only simulates work by waiting five seconds and returning the message length.

## Run the tests

You need Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
SECRET_KEY=any-value pytest
```

The tests cover invalid input, a successful submission, a request with no token, and a second user trying to read someone else's task. Celery is mocked, so the tests need no Redis.

## CI and deployment

GitHub Actions runs the tests and builds the Docker image on every push. `main` is protected: changes go through a pull request and the `test` check has to pass before merging.

How I would deploy on AWS:

- Build the image in CI and tag it with the commit SHA, then push it to ECR.
- Run the API and the worker as two services on ECS Fargate, using that image.
- Put a manual approval step before the deploy, for example a GitHub environment with a required reviewer, so a person approves each release.
- Verify a release by logging in, submitting a task, reading its status, and watching the 5xx rate and the worker logs for a few minutes.
- Roll back by redeploying the previous image tag, which is possible because every image is tied to a commit.

I have not deployed this to AWS.

## AWS choices

The Terraform in `infra/terraform` is an example that I checked with `terraform validate`. I did not apply it.

- **VPC with private subnets only.** Nothing in it has a route to the internet.
- **Redis on ElastiCache.** It sits in the private subnets, and its security group only accepts port 6379 from the app's security group, not from any IP range. Encryption at rest and in transit is on, so the app would use a `rediss://` URL.
- **Secrets Manager.** The Django secret key has a secret slot in Terraform, and the value is set separately with the AWS CLI so it never appears in the repo or the Terraform state.
- **IAM role for the app.** It can read that one secret and nothing else.

Left out on purpose: the ECS service, the load balancer, and the network paths the app needs to pull images and write logs (VPC endpoints or a NAT gateway). I would add these next. The database is SQLite on a Docker volume, which only works for one API container, so I would move it to RDS.

## Security

- **Authentication.** Token authentication, with `IsAuthenticated` as the global default. Every endpoint is locked unless it is opened on purpose, and the only open one is the login endpoint. It has no rate limiting yet, so throttling is the first thing I would add.
- **Task ownership.** Each task is saved in the database with its owner. The status view looks up the task by ID and the logged-in user before it asks Celery anything. Someone else's task and a task that doesn't exist both return 404, so task IDs can't be probed. `tasks/test_status.py` has a test where a second user asks for another user's task and gets a 404 without Celery being called.
- **Redis stays private.** Locally it has no published port, so only the other containers can reach it. On AWS it sits in private subnets behind the security group rule above.
- **Secrets and permissions.** No secrets are in the repo. `.env` is ignored by Git and `.env.example` only shows which variables exist. The app refuses to start without a `SECRET_KEY`, and `DEBUG` is off unless set. The container runs as a non-root user. On AWS the secret lives in Secrets Manager and the role has read access to that one secret.
- **If a deployment credential shows unexpected activity:** pause deployments, roll back to the last good release, and disable the credential. Then use CloudTrail to see what it did and from where, and check whether any resources or permissions were changed.
- **Logs to preserve:** CloudTrail events for that credential, the CI run logs for recent deployments, and the API and worker logs from before and after the first error. Export them before anything is rotated or redeployed.

## Incident response

Scenario: shortly after a release, API errors go up and AWS reports unexpected activity with a deployment credential.

- Pause all deployments first, so nothing new ships while things are unstable. This is quick and safe whatever the cause.
- Roll back to the last known good release by redeploying the previous image tag. Before doing it, note the bad image tag and keep that image, so it can be inspected later.
- Disable the deployment credential straight away, because a rollback does not stop someone who has the key.
- Preserve evidence: export the CloudTrail events for that credential, the CI run logs, and the API and worker logs from before and after the first error.
- Investigate in CloudTrail: what the credential did, from where, and whether it created or changed anything such as new IAM users, roles or resources. Remove anything that should not be there. Also compare when the errors started with when the release went out. If the errors continue after the rollback, the release was not the cause.
- Verify recovery: issue a new credential with only the permissions it needs, submit a task, read its status, and watch the error rate until it is back to normal. Redeploy the fixed release only once the cause is known and the tests pass.
- Tell the team what happened, what is affected, that deployments are paused, and when the next update will come. Afterwards, write up the timeline and what to change.

## What I noticed in SmallWorld

I explored the photo upload feature by uploading pictures [to my profile / in a post / in a chat]. The concern I would prioritise when supporting it is the safety and privacy of uploaded images. Users send arbitrary files into storage, so a disguised file, an oversized upload or a misconfigured bucket could either harm the service or expose private photos. Photos can also carry metadata such as GPS location, so I would verify whether it is stripped before images are shown to other users. I did not test this in the app.

I would monitor:

- Upload rejection rate for size and file type. A sudden spike could mean probing, and a drop to zero could mean validation has stopped working. I would alert if it is well above its normal rate for a sustained period.
- Bucket access settings. I would alert on any change that makes the storage bucket public.
- Image-processing queue depth and failure rate. I would alert if the queue keeps growing or failures rise above their normal level.

If an alert fired, I would first check recent deployments and bucket policy changes, then pause uploads for the affected path while investigating.

## Use of AI tools

I used Claude (Anthropic) while building this: for syntax help, and for debugging, for example finding the missing package that stopped the worker container from starting. I wrote and ran the code myself, and I checked what I adopted by running the tests, running the full Docker Compose stack and checking that a second user gets a 404 for someone else's task, linting the workflow with actionlint, and running `terraform validate`.