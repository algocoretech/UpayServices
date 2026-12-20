from django.db.backends.mysql.base import DatabaseWrapper as MySQLDatabaseWrapper


class DatabaseWrapper(MySQLDatabaseWrapper):
    """
    Read-only MySQL database wrapper for the external tracking database alias ('tracking'),
    allowing connection to legacy MySQL 5.7.x remote hosts under Django 6.x without
    bypassing version checks on the primary 'default' database.
    """

    def check_database_version_supported(self):
        return None
