from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_process_init
from dependency_injector.wiring import inject, Provide

from app.container import Container
from app.domain.constants import TRACKED_TICKERS
from app.infrastructure.db.connection import init_db
from app.use_cases.sync_use_cases import SyncPipelineUseCase

celery_app = Celery(
    "stock_forecast_tasks",
    broker="sqla+sqlite:///celery_broker.sqlite",
    backend="db+sqlite:///celery_results.sqlite",
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
)

container = Container()


@worker_process_init.connect
def init_worker(**kwargs):
    init_db()
    container.wire(modules=["app.infrastructure.scheduler.celery_app"])


@celery_app.task(name="sync_market_data_task")
@inject
def run_scheduled_sync(
    pipeline: SyncPipelineUseCase = Provide[Container.sync_pipeline_use_case],
):
    init_db()
    pipeline.run(tickers=TRACKED_TICKERS)
    return f"Синхронизация {len(TRACKED_TICKERS)} тикеров выполнена успешно."


celery_app.conf.beat_schedule = {
    "daily-us-market-sync": {
        "task": "sync_market_data_task",
        "schedule": crontab(hour=21, minute=30, day_of_week="mon-fri"),
    },
}