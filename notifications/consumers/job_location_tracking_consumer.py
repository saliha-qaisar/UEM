import json
import logging
from channels.db import database_sync_to_async
from django.db import transaction
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils.timezone import now
from django.conf import settings
import redis.asyncio as redis

from users.utils import clean_error_message
from jobs.models import Job, JobEmployee
from jobs.enums import JobStatus, EmployeeJobStatus


redis_url = settings.CACHES["default"]["LOCATION"]

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


class JobLocationTrackingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        try:
            self.user = self.scope["user"]
            self.job_id = self.scope["job_id"]
            self.redis_key = f"job:{self.job_id}:employee_locations"
            self.redis_ttl = 1800
            self.redis_client = redis.from_url(redis_url, decode_responses=True)

            self.group_name = f"job_{self.job_id}"

            await self._check_location_tracking_eligibility(job_id=self.job_id)

            await self.accept()
            logger.info(
                f"[CONNECT] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id}"
            )

            if not await database_sync_to_async(self.user._is_employee)():
                await self.channel_layer.group_add(self.group_name, self.channel_name)
                await self.broadcast_existing_employee_location_handler()

        except Exception as e:
            err_message = clean_error_message(str(e))
            user_id = getattr(getattr(self, "user", None), "id", None)
            job_id = getattr(self, "job_id", None)

            logger.exception(
                f"[CONNECT ERROR] Job Location Tracking Consumer | user: {user_id} | job: {job_id} | error: {err_message}"
            )
            await self.close(code=400)
            return

    async def disconnect(self, code):
        try:
            user_id = getattr(getattr(self, "user", None), "id", None)
            job_id = getattr(self, "job_id", None)

            logger.info(
                f"[DISCONNECT] Job Location Tracking Consumer | user: {user_id} | job: {job_id} |"
            )

            if await database_sync_to_async(self.user._is_employee)():
                employee_data = await self.redis_client.hget(
                    self.redis_key, self.user.id
                )
                if employee_data:
                    employee_location = json.loads(employee_data)
                    latitude = employee_location.get("latitude")
                    longitude = employee_location.get("longitude")
                    if latitude is not None and longitude is not None:
                        await self._save_employee_location(
                            latitude=latitude, longitude=longitude
                        )

            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        except Exception as e:
            err_message = clean_error_message(str(e))
            user_id = getattr(getattr(self, "user", None), "id", None)
            job_id = getattr(self, "job_id", None)

            logger.exception(
                f"[DISCONNECT ERROR] Job Location Tracking Consumer | user: {user_id} | job: {job_id} | error: {err_message}"
            )

    async def send_error(self, msg):
        await self.send(json.dumps({"type": "error", "data": {"message": msg}}))

    async def send_error_and_close(self, msg):
        await self.send(json.dumps({"type": "error", "data": {"message": msg}}))
        await self.close(code=400)
        return

    async def receive(self, text_data):
        try:
            payload = json.loads(text_data)
            event_type = payload["type"]
            data = payload["data"]

            logger.debug(
                f"[RECEIVE] Job Location Tracking Consumer | payload={payload}"
            )
            logger.info(
                f"[RECEIVE] Job Location Tracking Consumer | event_type: {event_type} | user: {self.user.id} | job: {self.job_id}"
            )

            try:
                await self._check_location_tracking_eligibility(job_id=self.job_id)
            except Exception as e:
                err_message = clean_error_message(str(e))
                logger.exception(
                    f"[RECEIVE ERROR] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} | error: {err_message}"
                )
                err_message = (
                    f"An error occurred while updating location. {err_message}."
                )
                await self.send_error_and_close(msg=err_message)
                return

            if (
                event_type == "update_employee_location"
                and await database_sync_to_async(self.user._is_employee)()
            ):
                await self.update_employee_location_handler(data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            logger.exception(
                f"[RECEIVE ERROR] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} | error: {err_message}"
            )
            err_message = f"An error occurred while updating location. {err_message}."
            await self.send_error(err_message)

    async def update_employee_location_handler(self, data):
        try:
            latitude = data.get("latitude", None)
            longitude = data.get("longitude", None)

            if not latitude or not longitude:
                raise Exception("Both latitude and longitude fields are required.")

            latitude, longitude = float(latitude), float(longitude)

            if not (16.0 <= latitude <= 32.5 and 34.0 <= longitude <= 55.7):
                raise Exception("Location must be within Saudi Arabia boundaries.")

            logger.info(
                f"[UPDATE] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} | latitude: {latitude} | longitude: {longitude}"
            )

            location_data = {
                "employee_id": self.user.id,
                "latitude": latitude,
                "longitude": longitude,
                "timestamp": now().isoformat(),
            }

            await self.redis_client.hset(
                self.redis_key, self.user.id, json.dumps(location_data)
            )

            await self.redis_client.expire(self.redis_key, self.redis_ttl)
            logger.info(
                f"[REDIS UPDATE SUCCESS] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id}"
            )

            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "broadcast_employee_location_handler",
                    "data": location_data,
                },
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            logger.exception(
                f"[UPDATE ERROR] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} | error: {err_message}"
            )
            err_message = (
                f"An error occurred while updating employee location. {err_message}."
            )
            await self.send_error(err_message)

    async def broadcast_employee_location_handler(self, event):
        try:
            payload = event.copy()

            payload = {
                "type": "broadcast_employee_location",
                "data": payload.get("data", {}),
            }

            await self.send(text_data=json.dumps(payload))
            logger.info(
                f"[BROADCAST] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} "
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            logger.exception(
                f"[BROADCAST ERROR] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} | error: {err_message}"
            )
            err_message = f"An error occurred while broadcasting latest employee location. {err_message}."
            await self.send_error(err_message)

    async def broadcast_existing_employee_location_handler(self):
        try:
            employees_locations = await self.redis_client.hgetall(self.redis_key)

            locations = [json.loads(val) for val in employees_locations.values()]

            if locations:
                await self.send(
                    json.dumps(
                        {"type": "broadcast_employee_location", "data": locations[0]}
                    )
                )
            else:
                await self.send(
                    json.dumps({"type": "broadcast_employee_location", "data": None})
                )

            logger.info(
                f"[BROADCAST] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id}"
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            logger.exception(
                f"[BROADCAST ERROR] Job Location Tracking Consumer | user: {self.user.id} | job: {self.job_id} | error: {err_message}"
            )
            err_message = f"An error occurred while broadcasting employees locations. {err_message}"
            await self.send_error(err_message)

    @database_sync_to_async
    def _check_location_tracking_eligibility(self, job_id):
        try:
            job = Job.objects.get(id=job_id)
        except Job.DoesNotExist:
            raise Exception("No job found with this ID.")

        # if job.status != JobStatus.EMPLOYEE_ARRIVING.value:
        #     raise Exception(
        #         "Location tracking is only allowed for jobs with status 'Employee Arriving'."
        #     )

        if self.user._is_employee():
            try:
                job_emp = JobEmployee.objects.get(employee=self.user, job=job)
            except JobEmployee.DoesNotExist:
                raise Exception("You are not assigned to this job.")

            if job_emp.status != EmployeeJobStatus.EMPLOYEE_ARRIVING.value:
                raise Exception(
                    "Location tracking can only be enabled while you're en route to the job."
                )

            tracked_employee_ids = list(
                JobEmployee.objects.filter(job=job, is_tracked=True).values_list(
                    "employee_id", flat=True
                )
            )

            if tracked_employee_ids:
                if self.user.id not in tracked_employee_ids:
                    raise Exception(
                        "Another employee is already sharing their live location for this job."
                    )
            else:
                job_emp.is_tracked = True
                job_emp.save(update_fields=["is_tracked"])

    @database_sync_to_async
    def _save_employee_location(self, latitude, longitude):
        with transaction.atomic():
            job_emp = JobEmployee.objects.get(job__id=self.job_id, employee=self.user)
            job_emp.latitude = latitude
            job_emp.longitude = longitude
            job_emp.save(update_fields=["latitude", "longitude"])
