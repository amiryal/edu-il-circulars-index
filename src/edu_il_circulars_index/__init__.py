def main():
    import logging
    import os
    import sys

    import luigi
    from luigi.execution_summary import LuigiStatusCode

    from . import tasks

    task_by_name = {
        name.removesuffix("Task"): task
        for name, task in tasks.__dict__.items()
        if name.endswith("Task")
    }

    if len(sys.argv) < 2 or sys.argv[1] not in task_by_name:
        sys.exit(f"Usage: {sys.argv[0]} <{'|'.join(task_by_name.keys())}>")

    logging.basicConfig(stream=sys.stderr, level=os.environ.get("LOGLEVEL", "INFO"))
    task = task_by_name[sys.argv[1]]
    try:
        input_args = [sys.argv[2]]
    except IndexError:
        input_args = []
    result = luigi.build(
        [task(*input_args)], local_scheduler=True, detailed_summary=True
    )
    if result.status not in (
        LuigiStatusCode.SUCCESS,
        LuigiStatusCode.SUCCESS_WITH_RETRY,
        LuigiStatusCode.NOT_RUN,
    ):
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
