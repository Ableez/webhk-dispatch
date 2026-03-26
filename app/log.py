import structlog


def setupLog():
    """json logs everywhere, bind reqId per delivery"""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
    )


def getLog():
    return structlog.get_logger()


def bindReq(reqId: str):
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(reqId=reqId)
