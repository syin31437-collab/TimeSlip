"""Hermes 0.17 plugin. Only the human CLI owns the branch controls."""

from .timeline import Timeline


def options(parser):
    parser.add_argument(
        "--chat", default="default", help="Independent protected conversation"
    )
    parser.add_argument("--ask", help="One prompt or /slip command, then exit")
    parser.add_argument(
        "--review-every",
        type=int,
        default=10,
        help="Hermes memory review cadence (turns)",
    )
    parser.add_argument("--model", default="deepseek-flash", help="DeepSeek model id")


def main(args):
    import os
    from pathlib import Path

    import hermes_constants
    from hermes_cli.runtime_provider import resolve_runtime_provider

    t = Timeline(
        hermes_constants.get_hermes_home() / "timeslip" / "v1",
        args.chat,
        Path(hermes_constants.__file__).resolve().parent,
    )

    def run(line):
        peek = line.startswith("/slip peek ")
        if peek:
            line = line[len("/slip peek ") :].strip()
        elif line.startswith("/slip"):
            return t.command(line)
        key = os.getenv("DEEPSEEK_API_KEY")
        if not key:
            runtime = resolve_runtime_provider(
                requested="deepseek", target_model=args.model
            )
            if runtime.get("provider") != "deepseek":
                raise RuntimeError("Configure the DeepSeek provider first.")
            key = runtime.get("api_key")
        if not key:
            raise RuntimeError("Set DEEPSEEK_API_KEY for the Hermes CLI.")
        result = t.turn(
            line, key, model=args.model, interval=args.review_every, peek=peek
        )
        suffix = " [memory review ran]" if result["review"] else ""
        return result["answer"] + suffix

    if args.ask is not None:
        print(run(args.ask))
        return
    print("TimeSlip · Hermes | /slip help | /exit | 本次仅使用隔离记忆、检索和文本工具")
    while True:
        try:
            line = input(t.position() + " > ").strip()
            if line == "/exit":
                break
            if line:
                print(run(line))
        except (KeyboardInterrupt, EOFError):
            break
        except (ValueError, RuntimeError, OSError) as e:
            print("TimeSlip ·", e)


def register(ctx):
    ctx.register_cli_command(
        name="timeslip",
        help="Start or resume a protected Hermes chat",
        setup_fn=options,
        handler_fn=main,
    )
