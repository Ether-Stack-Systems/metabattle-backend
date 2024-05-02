from datetime import timedelta

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str

    mongodb_host: str
    mongodb_port: int
    db_name: str | None = None
    migrate: bool = True

    algo_mnemonic: str
    algod_address: str
    algod_token: str
    algo_indexer_address: str

    server_port: int = 5000
    workers_num: int = 1
    cors_allowed_origins: list[str] = ['*']
    log_level: str = 'INFO'
    jwt_secret_key: str
    admin_password: str

    log_to_airtable: bool = False
    airtable_api_key: str
    airtable_base_id: str
    airtable_table_name: str

    resend_failed_rewards: bool = False
    tx_wait_rounds: int = 4

    # TODO: different game settings class
    pve_meta_reward_amount: float = 1
    pve_max_score: int = 2
    pve_metapunks_multiplier: int = 3

    pve_bets_max_score: int = 3
    pve_bets_max_amount: float = 420
    bet_fee_percent: float | None = 0.025

    pve_limit_period: timedelta = timedelta(days=1)
    pve_battles_limit: int = 50

    app_tmp_dir: str | None = None  # TODO: remove, it is useless, needed only so it could be mentioned in env file for dcoker-compose lol

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8')


settings = Settings()
