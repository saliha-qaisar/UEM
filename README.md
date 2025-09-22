
# MEEM FACILITY API

## Project Overview

This is a Django-based application designed for creating and scheduling maintenance work, accumulating feedback and gathering insights. The project includes essential endpoints for creating and scheduling maintenance work, accumulating feedback and gathering insights, and it uses Postman Collection for API testing.

## Prerequisite

### 1. Python Version

```
Python v3.12+
```

This project requires **PostgreSQL with PostGIS extension** enabled.

#### Install PostgreSQL + PostGIS

## Setup Instructions

### 1. Clone the Repository

```bash
git clone git@github.com:devsinc-llc/meem-facility-api.git
cd meem-facility-api
```

### 2. Create a Virtual Environment

It is recommended to use a virtual environment to manage your project dependencies.

```bash
python3 -m venv venv
source venv/bin/activate
```



### 3. Install Dependencies

Make sure you have all the required dependencies listed in the `requirements.txt`.

```bash
pip install -r requirements.txt
```
``` For The

Also install `libmagic`

#### For MacOS:
```bash
brew install libmagic
```

### 4. Set Up the Environment Variables

Before running the application, create a `.env` file from the provided `.env.example` and update it with the necessary information.


### 5. Run Migrations

Run the following commands to set up your PostgreSQL database:

```bash
python3 manage.py migrate
```

### 6. Install Pre-commit Hooks

To maintain code quality, pre-commit hooks have been configured. Make sure to install them before committing any changes:

```bash
pre-commit install
```
### 7. Run Seeding Files

To add dummy data you need to run seeding file in the sequence:

```bash
python3 manage.py seed_user_data
```
```bash
python3 manage.py seed_jobs_data
```
### 8. Run the Application

Start the Django server using the following command:

```bash
python3 manage.py runserver
```
### 9. Install Redis

To handle background tasks efficiently, the project uses Redis as the message broker for Celery.

#### i. For Ubuntu/Debian:
```bash
sudo apt update
sudo apt install redis-server
```
Start and enable Redis:
```bash
sudo systemctl start redis-server
sudo systemctl enable redis-server
```

Verify Redis installation:
```bash
redis-cli ping
```

It should return `PONG`.
#### ii. For macOS (using Homebrew):
```bash
brew install redis
brew services start redis
```
#### iii. For Windows:

Download Redis from [Memurai](https://www.memurai.com/) or [MSOpenTech Redis](https://github.com/microsoftarchive/redis) (since official Redis is not available for Windows).

### 10. Start Celery Worker
Before using Celery. Please install in linux by using this command:
```bash
sudo apt install celery
```
After installing Redis and Celery now, start the Celery worker using:
```bash
 celery -A meem_facility_api worker -Q worker_assignment,pre_expiry_job_checkup,post_expiry_job_checkup,default,nightly,job_completion_refund,job_cancellation_refund --loglevel=info -c 2 -E
```
---

### 11. Start Celery beat

Start Celery Beat worker using:
```bash
celery -A meem_facility_api beat --loglevel=info
```
---

### 12. Start Uvicorn Server:
Start uvicorn server using:
```bash
uvicorn meem_facility_api.asgi:application --port 8000 --reload
```
---

### 13. Make staticfiles folder:
Now we are using uvicorn it doesn't automatically load static files. We have to load it.
```bash
python manage.py collectstatic --noinput
```


### 14. Helpful Commands to Manually Seed data:
#### ✅ To seed slots of a specific date
```bash
python3 manage.py seed_jobs_data --seed one_day_slot --date 2025-05-30
```

#### ✅ To seed slots of next valid date
```bash
python3 manage.py seed_jobs_data --seed one_day_slot

```
#### ✅ To delete previous slots
```bash
python3 manage.py seed_jobs_data --seed  delete_slot
```

#### ✅ To delete slots of a specific date
```bash
python3 manage.py seed_jobs_data --seed  delete_slot --date 2025-05-30
```
#### ✅ To create slots of all Segregation's
```bash
python3 manage.py seed_jobs_data --seed  slot
```

---
