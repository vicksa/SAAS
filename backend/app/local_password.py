from contextlib import contextmanager
from getpass import getpass

from .auth import fail, one, passwords, production, provider, run
from .db import session


def reset():
    if production or provider != "local":
        raise RuntimeError("Disponível somente em desenvolvimento local")
    email = input("E-mail local: ").strip().lower()
    password = getpass("Nova senha: ")
    if not 8 <= len(password) <= 128 or password != getpass("Repita a senha: "):
        raise ValueError("Senhas inválidas")
    with contextmanager(session)() as db:
        user = one(
            db,
            "update users set password=:p where email=:e and external_id is null returning id",
            p=passwords.hash(password),
            e=email,
        )
        if not user:
            fail("Conta local indisponível")
        run(db, "delete from sessions where user_id=:u", u=user.id)
    print("Senha alterada e sessões encerradas")


if __name__ == "__main__":
    reset()
