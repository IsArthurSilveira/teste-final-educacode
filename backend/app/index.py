import asyncio

from .rag import rebuild_index


async def main() -> None:
    indexed = await rebuild_index()
    print(f"Base Edu indexada: {indexed} trechos.")


if __name__ == "__main__":
    asyncio.run(main())
