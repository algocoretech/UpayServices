class ExternalTrackingRouter:
    """
    Ensure the external 'tracking' database connection is strictly read-only
    and never receives Django migrations or write operations.
    All Django models (including tracking.TrackingAttemptState and
    tracking.TrackingAccessLog) live on the 'default' database.
    """

    def db_for_read(self, model, **hints):
        return 'default'

    def db_for_write(self, model, **hints):
        return 'default'

    def allow_relation(self, obj1, obj2, **hints):
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if db == 'tracking':
            return False
        return db == 'default'
