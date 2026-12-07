import asyncio
import sys
from pathlib import Path

from fastapi import FastAPI

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from model.database import db_manager, lifespan


async def migrar_datos() -> None:
    async with lifespan(FastAPI()):
        usuarios_migrados = 0
        productos_migrados = 0

        # Migra usuarios antiguos de email a correo.
        cursor = db_manager.db.users.find(
            {"email": {"$exists": True}},
        )
        async for usuario in cursor:
            correo = usuario.get("email")
            if not isinstance(correo, str) or not correo.strip():
                continue
            correo = correo.strip().lower()
            await db_manager.db.users.update_one(
                {"_id": usuario["_id"]},
                {
                    "$set": {"correo": correo},
                    "$unset": {"email": ""},
                },
            )
            usuarios_migrados += 1

        # Migra productos antiguos de stock a unidades.
        cursor = db_manager.db.productos.find(
            {
                "unidades": {"$exists": False},
                "stock": {"$exists": True},
            },
        )
        async for producto in cursor:
            stock = producto.get("stock")
            if not isinstance(stock, int):
                continue
            await db_manager.db.productos.update_one(
                {"_id": producto["_id"]},
                {
                    "$set": {"unidades": max(stock, 0)},
                    "$unset": {"stock": ""},
                },
            )
            productos_migrados += 1

        print(f"Usuarios migrados: {usuarios_migrados}")
        print(f"Productos migrados: {productos_migrados}")


if __name__ == "__main__":
    asyncio.run(migrar_datos())
