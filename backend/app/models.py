"""Import every model so SQLAlchemy metadata (and Alembic autogenerate) sees the full schema."""

from app.core.models import (  # noqa: F401
    AuditEvent,
    DataSource,
    DeploymentMarker,
    IdempotencyKey,
    Job,
    MediaUpload,
    ServiceApiKey,
)
from app.domains.billing.models import (  # noqa: F401
    BillingEvent,
    Entitlement,
    Plan,
    PlanProviderProduct,
    Purchase,
)
from app.domains.creators.models import (  # noqa: F401
    Creator,
    CreatorApplication,
    CreatorProgramme,
    CreatorRewardEligibility,
    PointsLedgerEntry,
    ReferralAttribution,
)
from app.domains.crowds.besttime.models import (  # noqa: F401
    BestTimeBalanceSnapshot,
    BestTimeBudgetAlert,
    BestTimeCounter,
    BestTimeDemand,
    BestTimeInflight,
    BestTimeMapping,
    BestTimeUsage,
    BestTimeVenue,
)
from app.domains.crowds.models import (  # noqa: F401
    CrowdAggregate,
    CrowdAlertSubscription,
    CrowdCondition,
    CrowdObservation,
    CrowdPrediction,
    CrowdSourceReading,
    PredictionModel,
    PresenceEvent,
    VenuePresence,
)
from app.domains.discovery.models import (  # noqa: F401
    CurationBatch,
    CurationChange,
    Destination,
    DestinationCategory,
    DestinationClassification,
    DestinationDuplicateReview,
    DestinationOsmRef,
    DestinationPhoto,
    DestinationPublication,
    LaunchArea,
    LocalAwarenessCategory,
    LocalAwarenessFlag,
    LocalAwarenessReport,
    LocalAwarenessVote,
    Place,
    TimezoneArea,
    VenueIngestionRun,
)
from app.domains.engagement.models import Footprint, FootprintFlag, FootprintReaction, WishlistItem  # noqa: F401
from app.domains.maps.models import MapPackage, MapPackageAsset, MapRegion  # noqa: F401
from app.domains.notifications.models import (  # noqa: F401
    Notification,
    NotificationPreferences,
    PushDelivery,
    PushToken,
)
from app.domains.support.models import SupportRequest  # noqa: F401
from app.domains.users.models import (  # noqa: F401
    AuthIdentity,
    AuthSession,
    RefreshToken,
    UsedIdToken,
    User,
    UserConsent,
    UserPreferences,
    UserRole,
)
