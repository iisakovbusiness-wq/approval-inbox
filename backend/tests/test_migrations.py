from alembic import command
from alembic.config import Config


def test_models_and_migrations_agree(alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migrations_can_be_undone_and_repeated(alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
