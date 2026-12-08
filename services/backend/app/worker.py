from redis import Redis
from rq import Worker
from rq.serializers import JSONSerializer
from .config import settings
from .jobs import recover

if __name__=='__main__':
    # Recovery must not age-delete cached sources or existing exports. Retention
    # cleanup is an explicit operator CLI action, separate from a safe restart.
    recover()
    from .outreach import recover_outreach
    recover_outreach()
    Worker(['research'],connection=Redis.from_url(settings.valkey_url),serializer=JSONSerializer).work(with_scheduler=True)
