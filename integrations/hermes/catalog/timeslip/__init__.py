"""The sole entry point is a human CLI command. No model-facing Hermes hooks."""

from hermes_sdk import CliArgument, CliContext, CliResult, Plugin

plugin = Plugin()


@plugin.cli_command(
    "timeslip",
    "Start a branch-local DeepSeek chat. Use --ask '/slip help' for local commands.",
    arguments=(
        CliArgument("--chat", "Protected chat name", default="default"),
        CliArgument("--ask", "One message or local command"),
        CliArgument("--lang", "Interface language", choices=("auto", "en", "zh")),
        CliArgument(
            "--review-every", "Review notes every N turns", kind=int, default=10
        ),
        CliArgument("--model", "DeepSeek model", default="deepseek-flash"),
    ),
)
def main(ctx: CliContext, args):
    from .conversation import Conversation
    from .store import UserError

    try:
        chat = Conversation(ctx.services, args["chat"])
        if args.get("lang"):
            value = chat.language(args["lang"])
            if args.get("ask") is None:
                return value

        def respond(line):
            text = chat.respond(
                line, interval=args["review_every"], model=args["model"]
            )
            # Stored text stays verbatim. Do not execute terminal control sequences.
            return "".join(c for c in text if c.isprintable() or c in "\n\t")

        if args.get("ask") is not None:
            return respond(args["ask"])
        if not ctx.interactive:
            return CliResult(
                chat.ui("Use --ask in scripts.", "非交互模式请使用 --ask。"), 2
            )
        ctx.echo(
            chat.ui(
                "TimeSlip · Protected chat via DeepSeek (paid). /slip help · /exit",
                "TimeSlip · DeepSeek 受保护对话（付费）。/slip help · /exit",
            )
        )
        while True:
            line = ctx.ui.ask(chat.position() + " > ")
            if line is None or line.strip() == "/exit":
                return None
            if line.strip():
                try:
                    ctx.echo(respond(line))
                except UserError as exc:
                    ctx.echo(str(exc))
    except UserError as exc:
        return CliResult(str(exc), 2)
    except Exception:  # noqa: BLE001 - never echo SDK errors, headers or prompts
        return CliResult(
            "TimeSlip · Request or storage unavailable / 请求或存储不可用", 1
        )
