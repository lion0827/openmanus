import argparse
import asyncio

from app.agent.manus import Manus
from app.logger import logger


async def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Run Manus agent with a prompt")
    parser.add_argument(
        "--prompt", type=str, required=False, help="Input prompt for the agent (non-interactive mode)"
    )
    args = parser.parse_args()

    # Create and initialize Manus agent
    agent = await Manus.create()
    try:
        if args.prompt:
            # Non-interactive mode: execute single prompt from command line and exit
            prompt = args.prompt
            if not prompt.strip():
                logger.warning("Empty prompt provided.")
                return

            logger.warning("Processing your request...")
            await agent.run(prompt)
            logger.info("Request processing completed.")
        else:
            # Interactive mode: keep asking for prompts until user types 'exit'
            while True:
                prompt = input("Enter your prompt (输入 exit 退出): ")
                if prompt.lower() == "exit":
                    break
                if not prompt.strip():
                    continue

                logger.warning("Processing your request...")
                await agent.run(prompt)
                logger.info("Request processing completed.")
    except KeyboardInterrupt:
        logger.warning("Operation interrupted.")
    finally:
        # Ensure agent resources are cleaned up before exiting
        await agent.cleanup()


if __name__ == "__main__":
    asyncio.run(main())