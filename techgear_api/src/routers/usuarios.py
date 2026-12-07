from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from passlib.context import CryptContext
from pymongo.errors import DuplicateKeyError

from model.auth import create_access_token, usuario_actual
from model.database import db_manager
from model.usuarios import UserCreate, UserLogin, UserLoginResponse, UserResponse

router = APIRouter(prefix="/usuarios", tags=["Usuarios"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def serializar_usuario(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "username": user["username"],
        "correo": user.get("correo", user.get("email")),
        "rol": user.get("rol", "cliente"),
    }


@router.post(
    "/registro",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_usuario(user: UserCreate):
    correo = str(user.correo).strip().lower()
    existente = await db_manager.db.users.find_one({"correo": correo})
    if existente is None:
        existente = await db_manager.db.users.find_one({"email": correo})
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya está registrado",
        )

    nuevo_usuario = {
        "correo": correo,
        "username": user.username,
        "hashed_password": pwd_context.hash(user.password),
        "rol": "cliente",
    }
    try:
        resultado = await db_manager.db.users.insert_one(nuevo_usuario)
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya está registrado",
        ) from error

    return {
        "id": str(resultado.inserted_id),
        "username": user.username,
        "correo": correo,
        "rol": "cliente",
    }


@router.post("/login", response_model=UserLoginResponse)
async def iniciar_sesion(user: UserLogin):
    correo = str(user.correo).strip().lower()
    try:
        existente = await db_manager.db.users.find_one({"correo": correo})
        if existente is None:
            existente = await db_manager.db.users.find_one({"email": correo})
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo consultar la información de usuarios",
        ) from error

    if not existente:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="El correo o la contraseña no son correctos",
        )

    hashed_password = existente.get("hashed_password")
    username = existente.get("username")
    correo_usuario = existente.get("correo", existente.get("email"))
    rol = existente.get("rol", "cliente")

    if not isinstance(hashed_password, str) or not hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="La cuenta no tiene una contraseña válida configurada",
        )
    if not isinstance(username, str) or not username.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta no tiene un nombre de usuario válido",
        )
    if not isinstance(correo_usuario, str) or not correo_usuario.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta no tiene un correo válido",
        )
    if rol not in {"cliente", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta tiene un rol no válido",
        )

    try:
        contrasena_valida = pwd_context.verify(user.password, hashed_password)
    except (ValueError, TypeError):
        contrasena_valida = False
    if not contrasena_valida:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="El correo o la contraseña no son correctos",
        )

    existente["username"] = username
    existente["correo"] = correo_usuario.strip().lower()
    existente["rol"] = rol
    usuario_normalizado = {
        "_id": existente["_id"],
        "username": username,
        "correo": correo_usuario.strip().lower(),
        "rol": rol,
    }
    return {
        **serializar_usuario(usuario_normalizado),
        "access_token": create_access_token(existente),
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserResponse)
async def obtener_usuario_actual(user: dict = Depends(usuario_actual)):
    return user
