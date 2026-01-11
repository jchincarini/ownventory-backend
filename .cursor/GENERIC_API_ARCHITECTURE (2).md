# Architecture API Modulaire - Guide Générique

## Vue d'ensemble

Cette documentation décrit une architecture API modulaire et scalable, réutilisable pour n'importe quel projet. Elle suit les principes de séparation des responsabilités, d'injection de dépendances et de gestion flexible des fonctionnalités.

## Principes architecturaux

### 1. Séparation des responsabilités (SoC)

L'API est organisée en couches distinctes :

```
api/
├── main.py              # Point d'entrée FastAPI
└── routers/             # Endpoints HTTP
    ├── auth.py
    ├── users.py
    ├── resources.py
    └── ...

app/services/
├── auth.py              # Authentification & dépendances
├── models.py           # Modèles Pydantic
├── user_service.py     # Service principal (logique métier)
├── resource_service.py # Service spécialisé
└── entitlements.py     # Gestion des features/limits
```

### 2. Pattern Service Layer

Chaque domaine métier a son propre service qui encapsule la logique :

- **UserService** : Profils, abonnements, ressources utilisateur
- **ResourceService** : Gestion des ressources métier
- **EntitlementService** : Features, limites, usage tracking

### 3. Dependency Injection avec FastAPI

Utilisation de `Depends()` pour injecter les dépendances :

```python
@router.get("/me")
async def get_me(user_id: UUID = Depends(get_current_user_id)):
    return await user_service.get_me(user_id)
```

## Architecture du système /me

### Vue d'ensemble

Le système `/me` est un endpoint central qui retourne toutes les informations de l'utilisateur authentifié en une seule requête. Il agrège :
- Profil utilisateur
- Paramètres
- Abonnement avec plan
- Entitlements (features et limites)
- Usage (statistiques d'utilisation)

### Structure de la réponse /me

```python
class UserResponse(BaseModel):
    """Full user data for /me endpoint."""
    profile: UserProfile
    settings: UserSettings
    subscription: SubscriptionWithPlan
    entitlements: UserEntitlements
    usage: UserUsage
```

### Implémentation du service

```python
class UserService:
    async def get_me(self, user_id: UUID) -> UserResponse:
        """Get full user data for /me endpoint."""
        # 1. Récupérer le profil
        profile = await self.get_profile(user_id)
        if not profile:
            raise ValueError("Profile not found")
        
        # 2. Récupérer les paramètres
        settings = await self.get_settings(user_id)
        if not settings:
            raise ValueError("Settings not found")
        
        # 3. Récupérer l'abonnement avec plan et prix
        subscription = await self.get_subscription(user_id)
        if not subscription:
            raise ValueError("Subscription not found")
        
        # 4. Récupérer les entitlements (toutes les features avec leurs valeurs)
        entitlements = await entitlement_service.get_user_entitlements(user_id)
        
        # 5. Récupérer l'usage (statistiques quotidiennes/mensuelles)
        usage = await entitlement_service.get_user_usage(user_id)
        
        # 6. Mettre à jour last_seen
        await self.update_last_seen(user_id)
        
        return UserResponse(
            profile=profile,
            settings=settings,
            subscription=subscription,
            entitlements=entitlements,
            usage=usage,
        )
```

### Endpoint /me dans le router

```python
@router.get("/me", response_model=UserResponse)
async def get_me(user_id: UUID = Depends(get_current_user_id)):
    """
    Get current user's full profile, settings, subscription, entitlements, and usage.
    """
    try:
        return await user_service.get_me(user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
```

### Endpoints /me spécialisés

Pour éviter de tout charger à chaque fois, on peut créer des endpoints spécialisés :

```python
@router.get("/me/profile", response_model=UserProfile)
async def get_my_profile(user_id: UUID = Depends(get_current_user_id)):
    """Get current user's profile only."""
    profile = await user_service.get_profile(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile

@router.patch("/me/profile", response_model=UserProfile)
async def update_my_profile(
    update: UserProfileUpdate,
    user_id: UUID = Depends(get_current_user_id),
):
    """Update current user's profile."""
    if update.username:
        available = await user_service.check_username_available(
            update.username, exclude_user_id=user_id
        )
        if not available:
            raise HTTPException(status_code=400, detail="Username already taken")
    
    try:
        return await user_service.update_profile(user_id, update)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/me/settings", response_model=UserSettings)
async def get_my_settings(user_id: UUID = Depends(get_current_user_id)):
    """Get current user's settings."""
    settings = await user_service.get_settings(user_id)
    if not settings:
        raise HTTPException(status_code=404, detail="Settings not found")
    return settings

@router.patch("/me/settings", response_model=UserSettings)
async def update_my_settings(
    update: UserSettingsUpdate,
    user_id: UUID = Depends(get_current_user_id),
):
    """Update current user's settings."""
    try:
        return await user_service.update_settings(user_id, update)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/me/entitlements", response_model=UserEntitlements)
async def get_my_entitlements(user_id: UUID = Depends(get_current_user_id)):
    """
    Get current user's effective entitlements.
    Shows all features with their effective values (from plan or overrides).
    """
    return await entitlement_service.get_user_entitlements(user_id)

@router.get("/me/usage", response_model=UserUsage)
async def get_my_usage(user_id: UUID = Depends(get_current_user_id)):
    """Get current user's usage statistics."""
    return await entitlement_service.get_user_usage(user_id)

@router.get("/me/check-limit/{feature_code}", response_model=UsageCheckResult)
async def check_my_limit(
    feature_code: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Check if user is under the limit for a specific feature.
    Useful before starting an action that consumes quota.
    """
    return await entitlement_service.check_limit(user_id, feature_code)
```

### Modèles pour /me

```python
# Profil utilisateur
class UserProfile(BaseModel):
    id: UUID
    username: Optional[str] = None
    email: Optional[str] = None
    display_name: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    is_verified: bool = False
    is_admin: bool = False
    created_at: datetime
    updated_at: datetime
    last_seen_at: Optional[datetime] = None

# Paramètres utilisateur
class UserSettings(BaseModel):
    user_id: UUID
    language: str = "en"
    timezone: str = "UTC"
    email_notifications: bool = True
    email_weekly_digest: bool = True
    push_notifications: bool = True
    profile_public: bool = False
    theme: str = "system"
    updated_at: datetime

# Abonnement avec plan
class SubscriptionWithPlan(BaseModel):
    id: UUID
    user_id: UUID
    plan_id: UUID
    status: SubscriptionStatus
    plan: SubscriptionPlan
    price: Optional[SubscriptionPrice] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    created_at: datetime

# Entitlements
class UserEntitlements(BaseModel):
    user_id: UUID
    plan_code: str
    plan_name: str
    entitlements: list[UserEntitlement] = []

class UserEntitlement(BaseModel):
    feature_code: str
    feature_name: str
    value: str
    value_type: FeatureValueType
    source: str  # "plan", "override", "default"
    unit: Optional[str] = None
    reset_period: Optional[str] = None

# Usage
class UserUsage(BaseModel):
    user_id: UUID
    daily: list[UsageDaily] = []
    monthly: list[UsageMonthly] = []

class UsageDaily(BaseModel):
    feature_code: str
    usage_date: datetime
    current_usage: int
    limit: str  # "unlimited" or integer as string
    remaining: Optional[int] = None
```

## Structure détaillée

### 1. Routers (Endpoints HTTP)

**Localisation** : `api/routers/`

**Responsabilités** :
- Définir les routes HTTP
- Valider les entrées (via Pydantic)
- Gérer les erreurs HTTP
- Appeler les services appropriés

**Exemple** : `routers/users.py`

```python
from fastapi import APIRouter, Depends
from uuid import UUID
from app.services.auth import get_current_user_id
from app.services.user_service import user_service

router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_me(user_id: UUID = Depends(get_current_user_id)):
    """Get current user's full profile."""
    return await user_service.get_me(user_id)
```

**Bonnes pratiques** :
- Un router par domaine fonctionnel
- Utiliser `response_model` pour la documentation OpenAPI
- Gérer les erreurs avec `HTTPException`
- Séparer les endpoints publics et authentifiés

### 2. Services (Logique métier)

**Localisation** : `app/services/`

**Pattern Singleton** :

```python
class UserService:
    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_database_client()
        return self._db

# Singleton instance
user_service = UserService()
```

**Avantages** :
- Réutilisation de la connexion DB
- Accès global au service
- Initialisation paresseuse

**Structure d'un service** :

```python
class UserService:
    """Service for user operations."""

    # ============================================
    # USER PROFILE
    # ============================================

    async def get_profile(self, user_id: UUID) -> Optional[UserProfile]:
        """Get user profile by ID."""
        result = self.db.table("user_profiles")...
        return self._parse_profile(result.data)

    def _parse_profile(self, data: dict) -> UserProfile:
        """Parse profile data from database."""
        return UserProfile(...)
```

**Organisation** :
- Méthodes publiques async pour les opérations
- Méthodes privées `_parse_*` pour la transformation des données
- Sections commentées pour la navigation

### 3. Modèles Pydantic

**Localisation** : `app/services/models.py`

**Structure** :

```python
# Base models
class UserProfileBase(BaseModel):
    username: Optional[str] = None
    display_name: Optional[str] = None

# Database models
class UserProfile(UserProfileBase):
    id: UUID
    email: Optional[str] = None
    created_at: datetime

# Update models
class UserProfileUpdate(BaseModel):
    username: Optional[str] = None
    display_name: Optional[str] = None

# Response models
class UserResponse(BaseModel):
    profile: UserProfile
    settings: UserSettings
    subscription: SubscriptionWithPlan
```

**Hiérarchie** :
1. `*Base` : Champs communs
2. Modèle principal : Avec ID et timestamps
3. `*Update` : Champs optionnels pour les mises à jour
4. `*Response` : Modèles de réponse combinés

### 4. Authentification

**Localisation** : `app/services/auth.py`

**Dépendances FastAPI** :

```python
async def get_current_user_id(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> UUID:
    """Validate JWT and return the user ID."""
    if credentials is None:
        raise AuthError("No authorization token provided")
    
    token = credentials.credentials
    # Validate token...
    
    return UUID(user_id)
```

**Utilisation** :

```python
@router.get("/me")
async def get_me(user_id: UUID = Depends(get_current_user_id)):
    ...
```

**Variantes** :
- `get_current_user_id` : Requiert authentification
- `get_current_user_id_optional` : Optionnel
- `get_current_admin_id` : Requiert admin

**Dépendances avancées** :

```python
class RequireFeature:
    """Dependency to require a specific feature."""
    def __init__(self, feature_code: str):
        self.feature_code = feature_code
    
    async def __call__(self, user_id: UUID = Depends(get_current_user_id)) -> None:
        has_feature = await entitlement_service.has_feature(user_id, self.feature_code)
        if not has_feature:
            raise ForbiddenError(f"Feature '{self.feature_code}' not available")
```

### 5. Entitlements & Usage Tracking

**Localisation** : `app/services/entitlements.py`

**Gestion des features** :

```python
async def get_feature_value(self, user_id: UUID, feature_code: str) -> str:
    """Get effective feature value (override > plan > default)."""
    result = self.db.rpc(
        "get_user_feature",
        {"p_user_id": str(user_id), "p_feature_code": feature_code}
    ).execute()
    return result.data if result.data else "false"
```

**Vérification des limites** :

```python
async def check_limit(self, user_id: UUID, feature_code: str) -> UsageCheckResult:
    """Check if user is under the limit."""
    limit_str = await self.get_feature_value(user_id, feature_code)
    
    if limit_str == "unlimited":
        return UsageCheckResult(allowed=True, ...)
    
    current_usage = await self._get_daily_usage(user_id, feature_code)
    allowed = current_usage < int(limit_str)
    
    return UsageCheckResult(
        allowed=allowed,
        current_usage=current_usage,
        limit=limit_str,
        remaining=max(0, int(limit_str) - current_usage),
    )
```

## Points d'entrée

### main.py

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routers import auth, users, resources

app = FastAPI(
    title="My API",
    description="API description",
    version="0.1.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router, prefix="/api/v1", tags=["auth"])
app.include_router(users.router, prefix="/api/v1", tags=["users"])
app.include_router(resources.router, prefix="/api/v1", tags=["resources"])
```

## Système Features → Plans (Perks)

### Vue d'ensemble

Le système de gestion des fonctionnalités suit une hiérarchie claire : **Features** → **Plan Features** → **User Overrides**. Cette architecture permet une gestion flexible des abonnements et des permissions.

### Architecture en 3 niveaux

```
┌─────────────────────────────────────────────────────────┐
│ 1. FEATURES (Définition globale)                        │
│    - code: 'resource_limit_daily'                       │
│    - name: 'Limite de ressources par jour'              │
│    - value_type: 'integer'                              │
│    - default_value: '10'                                 │
│    - category: 'limits'                                 │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ 2. PLAN_FEATURES (Valeur par plan)                      │
│    Plan "Basic":  value = '10'                         │
│    Plan "Pro":    value = '100'                        │
│    Plan "Premium": value = 'unlimited'                  │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ 3. USER_FEATURE_OVERRIDES (Override individuel)        │
│    User A: value = '50' (reason: 'promo')             │
│    User B: value = 'unlimited' (reason: 'grandfathered')│
└─────────────────────────────────────────────────────────┘
```

### Résolution des valeurs (Priorité)

Lorsqu'on demande la valeur d'une feature pour un utilisateur, le système résout dans cet ordre :

1. **Override** (priorité la plus haute)
   - Valeur personnalisée pour l'utilisateur
   - Raisons : `referral`, `grandfathered`, `promo`, `beta_tester`, `manual`
   - Peut expirer (`expires_at`)

2. **Plan Feature**
   - Valeur définie dans le plan de l'utilisateur
   - Dépend de l'abonnement actif

3. **Default Value**
   - Valeur par défaut de la feature
   - Utilisée si aucun plan ni override

### Structure de la base de données

#### Table `features`

Définit les fonctionnalités disponibles dans le système :

```sql
CREATE TABLE features (
    id UUID PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,              -- 'resource_limit_daily'
    name TEXT NOT NULL,                      -- 'Limite de ressources par jour'
    description TEXT,
    value_type TEXT NOT NULL,               -- 'boolean', 'integer', 'string'
    unit TEXT,                               -- 'items', 'GB', etc.
    reset_period TEXT,                      -- 'daily', 'monthly'
    default_value TEXT,                     -- '10'
    category TEXT,                           -- 'limits', 'features', 'support'
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
);
```

**Exemples de features** :

```python
# Limite quotidienne
{
    "code": "resource_limit_daily",
    "name": "Limite de ressources par jour",
    "value_type": "integer",
    "unit": "items",
    "reset_period": "daily",
    "default_value": "10",
    "category": "limits"
}

# Feature booléenne
{
    "code": "api_access",
    "name": "Accès API",
    "value_type": "boolean",
    "default_value": "false",
    "category": "features"
}

# Limite illimitée
{
    "code": "storage_limit",
    "name": "Limite de stockage",
    "value_type": "integer",
    "default_value": "unlimited",
    "category": "limits"
}
```

#### Table `subscription_plans`

Définit les plans d'abonnement :

```sql
CREATE TABLE subscription_plans (
    id UUID PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,              -- 'basic', 'pro', 'premium'
    name TEXT NOT NULL,                     -- 'Basic', 'Pro', 'Premium'
    tagline TEXT,
    description TEXT,
    stripe_product_id TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    is_default BOOLEAN DEFAULT FALSE,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
);
```

#### Table `plan_features`

Associe une feature à un plan avec une valeur spécifique :

```sql
CREATE TABLE plan_features (
    id UUID PRIMARY KEY,
    plan_id UUID REFERENCES subscription_plans(id),
    feature_id UUID REFERENCES features(id),
    value TEXT NOT NULL,                    -- '100', 'unlimited', 'true'
    created_at TIMESTAMPTZ,
    UNIQUE(plan_id, feature_id)
);
```

**Exemple** :

```python
# Plan "Pro" avec 100 ressources par jour
{
    "plan_id": "pro-plan-uuid",
    "feature_id": "resource-limit-daily-uuid",
    "value": "100"
}

# Plan "Premium" avec accès illimité
{
    "plan_id": "premium-plan-uuid",
    "feature_id": "resource-limit-daily-uuid",
    "value": "unlimited"
}
```

#### Table `user_feature_overrides`

Override individuel pour un utilisateur (grandfathering, promos, etc.) :

```sql
CREATE TABLE user_feature_overrides (
    id UUID PRIMARY KEY,
    user_id UUID REFERENCES user_profiles(id),
    feature_id UUID REFERENCES features(id),
    value TEXT NOT NULL,
    reason TEXT,                            -- 'referral', 'grandfathered', 'promo', etc.
    granted_by UUID,                         -- Admin qui a accordé
    expires_at TIMESTAMPTZ,                  -- Optionnel
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    UNIQUE(user_id, feature_id)
);
```

**Exemples** :

```python
# Bonus promotionnel
{
    "user_id": "user-uuid",
    "feature_id": "resource-limit-daily-uuid",
    "value": "50",  # 50 ressources au lieu de 10
    "reason": "promo"
}

# Grandfathering (ancien utilisateur)
{
    "user_id": "user-uuid",
    "feature_id": "resource-limit-daily-uuid",
    "value": "unlimited",
    "reason": "grandfathered",
    "expires_at": null  # Permanent
}
```

### Fonction PostgreSQL `get_user_feature`

Cette fonction résout automatiquement la valeur effective d'une feature :

```sql
CREATE OR REPLACE FUNCTION get_user_feature(
    p_user_id UUID,
    p_feature_code TEXT
)
RETURNS TEXT AS $$
DECLARE
    v_feature_id UUID;
    v_override_value TEXT;
    v_plan_value TEXT;
    v_default_value TEXT;
BEGIN
    -- 1. Récupérer l'ID de la feature
    SELECT id INTO v_feature_id
    FROM features
    WHERE code = p_feature_code AND is_active = TRUE;
    
    IF v_feature_id IS NULL THEN
        RETURN 'false';
    END IF;
    
    -- 2. Vérifier l'override (priorité la plus haute)
    SELECT value INTO v_override_value
    FROM user_feature_overrides
    WHERE user_id = p_user_id
      AND feature_id = v_feature_id
      AND (expires_at IS NULL OR expires_at > NOW());
    
    IF v_override_value IS NOT NULL THEN
        RETURN v_override_value;
    END IF;
    
    -- 3. Vérifier la valeur du plan
    SELECT pf.value INTO v_plan_value
    FROM plan_features pf
    JOIN subscriptions s ON s.plan_id = pf.plan_id
    WHERE s.user_id = p_user_id
      AND s.status = 'active'
      AND pf.feature_id = v_feature_id;
    
    IF v_plan_value IS NOT NULL THEN
        RETURN v_plan_value;
    END IF;
    
    -- 4. Retourner la valeur par défaut
    SELECT default_value INTO v_default_value
    FROM features
    WHERE id = v_feature_id;
    
    RETURN COALESCE(v_default_value, 'false');
END;
$$ LANGUAGE plpgsql;
```

### Relations Supabase dans le code

#### Syntaxe des jointures Supabase

Supabase détecte automatiquement les relations de clés étrangères et permet de les utiliser dans les `select()` :

```python
# Jointure simple (nom de table)
result = db.table("subscriptions").select(
    "*, subscription_plans(*), subscription_prices(*)"
).execute()

# Jointure avec champs spécifiques
result = db.table("plan_features").select(
    "value, features(code, name, value_type)"
).execute()

# Jointure avec FK explicite (quand plusieurs FKs)
result = db.table("resources").select(
    "*, categories!resources_category_id_fkey(name)"
).execute()
```

#### Exemple complet : Récupérer un plan avec ses features

```python
async def list_plans(self) -> list[SubscriptionPlanWithFeatures]:
    # 1. Récupérer tous les plans actifs
    plans_result = self.db.table("subscription_plans").select("*").eq("is_active", True).execute()
    
    plans = []
    for plan_data in plans_result.data or []:
        plan_id = plan_data["id"]
        
        # 2. Récupérer les features du plan avec jointure
        features_result = self.db.table("plan_features").select(
            "value, features(code, name, value_type, unit, category)"
        ).eq("plan_id", plan_id).execute()
        
        # 3. Parser les résultats (features est un objet imbriqué)
        features = []
        for pf in features_result.data or []:
            feature_data = pf.get("features", {})  # Objet imbriqué
            features.append(PlanFeatureValue(
                feature_code=feature_data.get("code", ""),
                feature_name=feature_data.get("name", ""),
                value=pf["value"],  # Valeur du plan_feature
                value_type=FeatureValueType(feature_data.get("value_type", "string")),
            ))
        
        plans.append(SubscriptionPlanWithFeatures(
            id=UUID(plan_data["id"]),
            code=plan_data["code"],
            name=plan_data["name"],
            features=features,  # Liste des features avec leurs valeurs
        ))
    
    return plans
```

### Utilisation dans le code

#### 1. Récupérer la valeur d'une feature

```python
from app.services.entitlements import entitlement_service

# Valeur brute (string) - utilise la fonction PostgreSQL get_user_feature
value = await entitlement_service.get_feature_value(user_id, "resource_limit_daily")
# Retourne: "100", "unlimited", "true", etc.

# Valeur typée (bool, int, str)
typed_value = await entitlement_service.get_feature_typed(user_id, "resource_limit_daily")
# Retourne: 100 (int), "unlimited" (str), True (bool), etc.

# Vérifier un booléen
has_access = await entitlement_service.has_feature(user_id, "api_access")
# Retourne: True ou False
```

#### 2. Vérifier une limite d'usage

```python
# Vérifier si l'utilisateur peut effectuer une action
check = await entitlement_service.check_limit(user_id, "resource_limit_daily")

if check.allowed:
    print(f"Utilisation: {check.current_usage}/{check.limit}")
    print(f"Restant: {check.remaining}")
else:
    print(f"Limite atteinte: {check.message}")
```

#### 3. Incrémenter l'usage

```python
# Vérifier et incrémenter atomiquement
check = await entitlement_service.check_and_increment(
    user_id, 
    "resource_limit_daily", 
    amount=1
)

if not check.allowed:
    raise HTTPException(403, "Limite atteinte")

# Ou simplement incrémenter
new_usage = await entitlement_service.increment_usage(
    user_id,
    "resource_limit_daily",
    amount=1
)
```

#### 4. Obtenir tous les entitlements

```python
entitlements = await entitlement_service.get_user_entitlements(user_id)

print(f"Plan: {entitlements.plan_name}")
for entitlement in entitlements.entitlements:
    print(f"{entitlement.feature_name}: {entitlement.value} (source: {entitlement.source})")
    # source peut être: "plan", "referral", "grandfathered", "default"
```

### Gestion admin

#### Créer une feature

```python
# POST /api/v1/admin/features
{
    "code": "resource_limit_daily",
    "name": "Limite de ressources par jour",
    "value_type": "integer",
    "unit": "items",
    "reset_period": "daily",
    "default_value": "10",
    "category": "limits"
}

# Implémentation
db.table("features").insert({
    "code": data.code,
    "name": data.name,
    "value_type": data.value_type.value,
    "unit": data.unit,
    "reset_period": data.reset_period.value if data.reset_period else None,
    "default_value": data.default_value,
    "category": data.category.value if data.category else None,
}).execute()
```

#### Assigner une feature à un plan

```python
# PATCH /api/v1/admin/plans/{plan_code}/features
{
    "features": {
        "resource_limit_daily": "100",
        "api_access": "true",
        "priority_support": "true"
    }
}

# Implémentation
plan_result = db.table("subscription_plans").select("id").eq("code", plan_code).single().execute()
plan_id = plan_result.data["id"]

for feature_code, value in data.features.items():
    # Récupérer l'ID de la feature
    feature_result = db.table("features").select("id").eq("code", feature_code).single().execute()
    feature_id = feature_result.data["id"]
    
    # Upsert dans plan_features (crée ou met à jour)
    db.table("plan_features").upsert({
        "plan_id": plan_id,
        "feature_id": feature_id,
        "value": value,
    }, on_conflict="plan_id,feature_id").execute()
```

#### Accorder un override

```python
# POST /api/v1/admin/users/{user_id}/overrides
{
    "feature_code": "resource_limit_daily",
    "value": "unlimited",
    "reason": "grandfathered",
    "expires_at": null
}

# Implémentation
feature = db.table("features").select("id").eq("code", feature_code).single().execute()
feature_id = feature.data["id"]

db.table("user_feature_overrides").upsert({
    "user_id": str(user_id),
    "feature_id": feature_id,
    "value": value,
    "reason": reason.value,
    "granted_by": str(granted_by) if granted_by else None,
    "expires_at": expires_at.isoformat() if expires_at else None,
}, on_conflict="user_id,feature_id").execute()
```

### Exemples concrets

#### Exemple 1 : Limite quotidienne

```python
# Feature
{
    "code": "resource_limit_daily",
    "value_type": "integer",
    "default_value": "10"
}

# Plan Basic
plan_features: {"resource_limit_daily": "10"}

# Plan Pro
plan_features: {"resource_limit_daily": "100"}

# Plan Premium
plan_features: {"resource_limit_daily": "unlimited"}

# Override pour un utilisateur beta
user_overrides: {
    "user_id": "beta-user",
    "feature_code": "resource_limit_daily",
    "value": "unlimited",
    "reason": "beta_tester"
}
```

#### Exemple 2 : Feature booléenne

```python
# Feature
{
    "code": "api_access",
    "value_type": "boolean",
    "default_value": "false"
}

# Plan Basic
plan_features: {"api_access": "false"}

# Plan Pro
plan_features: {"api_access": "true"}

# Vérification
has_api = await entitlement_service.has_feature(user_id, "api_access")
```

### Bonnes pratiques

1. **Nommage des features** :
   - Utiliser des codes explicites : `resource_limit_daily`, `api_access`
   - Préfixer par catégorie si nécessaire : `limits_`, `features_`

2. **Types de valeurs** :
   - `boolean` : Pour les features on/off
   - `integer` : Pour les limites numériques
   - `string` : Pour les valeurs spéciales comme `"unlimited"`

3. **Gestion des overrides** :
   - Toujours spécifier une `reason` pour le tracking
   - Utiliser `expires_at` pour les promos temporaires
   - Documenter les raisons de grandfathering

4. **Relations Supabase** :
   - Utiliser `table_name(*)` pour les jointures automatiques
   - Spécifier les champs si besoin : `table_name(field1, field2)`
   - Utiliser `!fk_name` pour les FKs explicites quand ambiguïté
   - Les résultats imbriqués sont des objets/dicts Python

5. **Performance** :
   - La fonction PostgreSQL `get_user_feature` est optimisée
   - Utiliser des index sur `(user_id, feature_id)`
   - Les jointures Supabase sont efficaces (une seule requête)
   - Cache les résultats si nécessaire

6. **Migration** :
   - Créer les features avant de les assigner aux plans
   - Tester la résolution avec différents scénarios
   - Documenter les valeurs par défaut
   - Vérifier que les FKs sont bien configurées dans Supabase

## Gestion des profils et paramètres

### Profil utilisateur

Le profil contient les informations publiques et privées de l'utilisateur :

```python
class UserService:
    async def get_profile(self, user_id: UUID) -> Optional[UserProfile]:
        """Get user profile by ID."""
        result = self.db.table("user_profiles").select("*").eq("id", str(user_id)).single().execute()
        
        if not result.data:
            return None
        
        return self._parse_profile(result.data)

    async def update_profile(
        self, user_id: UUID, update: UserProfileUpdate
    ) -> UserProfile:
        """Update user profile."""
        data = update.model_dump(exclude_unset=True)
        data["updated_at"] = datetime.utcnow().isoformat()
        
        result = self.db.table("user_profiles").update(data).eq("id", str(user_id)).execute()
        
        if not result.data:
            raise ValueError("Failed to update profile")
        
        return self._parse_profile(result.data[0])

    async def update_last_seen(self, user_id: UUID) -> None:
        """Update user's last seen timestamp."""
        self.db.table("user_profiles").update({
            "last_seen_at": datetime.utcnow().isoformat()
        }).eq("id", str(user_id)).execute()

    async def check_username_available(
        self, username: str, exclude_user_id: Optional[UUID] = None
    ) -> bool:
        """Check if username is available."""
        query = self.db.table("user_profiles").select("id").eq("username", username)
        
        if exclude_user_id:
            query = query.neq("id", str(exclude_user_id))
        
        result = query.execute()
        return len(result.data or []) == 0

    def _parse_profile(self, data: dict) -> UserProfile:
        """Parse profile data from database."""
        return UserProfile(
            id=UUID(data["id"]),
            username=data.get("username"),
            email=data.get("email"),
            display_name=data.get("display_name"),
            bio=data.get("bio"),
            avatar_url=data.get("avatar_url"),
            is_verified=data.get("is_verified", False),
            is_admin=data.get("is_admin", False),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            last_seen_at=datetime.fromisoformat(data["last_seen_at"]) if data.get("last_seen_at") else None,
        )
```

### Paramètres utilisateur

Les paramètres contiennent les préférences de l'utilisateur :

```python
class UserService:
    async def get_settings(self, user_id: UUID) -> Optional[UserSettings]:
        """Get user settings."""
        result = self.db.table("user_settings").select("*").eq("user_id", str(user_id)).single().execute()
        
        if not result.data:
            return None
        
        return self._parse_settings(result.data)

    async def update_settings(
        self, user_id: UUID, update: UserSettingsUpdate
    ) -> UserSettings:
        """Update user settings."""
        data = update.model_dump(exclude_unset=True)
        data["updated_at"] = datetime.utcnow().isoformat()
        
        result = self.db.table("user_settings").update(data).eq("user_id", str(user_id)).execute()
        
        if not result.data:
            raise ValueError("Failed to update settings")
        
        return self._parse_settings(result.data[0])

    def _parse_settings(self, data: dict) -> UserSettings:
        """Parse settings data from database."""
        return UserSettings(
            user_id=UUID(data["user_id"]),
            language=data.get("language", "en"),
            timezone=data.get("timezone", "UTC"),
            email_notifications=data.get("email_notifications", True),
            email_weekly_digest=data.get("email_weekly_digest", True),
            push_notifications=data.get("push_notifications", True),
            profile_public=data.get("profile_public", False),
            theme=data.get("theme", "system"),
            updated_at=datetime.fromisoformat(data["updated_at"]),
        )
```

### Abonnement avec plan

Récupération de l'abonnement avec les détails du plan et du prix :

```python
class UserService:
    async def get_subscription(self, user_id: UUID) -> Optional[SubscriptionWithPlan]:
        """Get user's subscription with plan details."""
        result = self.db.table("subscriptions").select(
            "*, subscription_plans(*), subscription_prices(*)"
        ).eq("user_id", str(user_id)).single().execute()
        
        if not result.data:
            return None
        
        return self._parse_subscription_with_plan(result.data)

    def _parse_subscription_with_plan(self, data: dict) -> SubscriptionWithPlan:
        """Parse subscription with plan from database."""
        plan_data = data.get("subscription_plans", {})
        price_data = data.get("subscription_prices")
        
        plan = SubscriptionPlan(
            id=UUID(plan_data["id"]),
            code=plan_data["code"],
            name=plan_data["name"],
            tagline=plan_data.get("tagline"),
            description=plan_data.get("description"),
            is_active=plan_data.get("is_active", True),
            created_at=datetime.fromisoformat(plan_data["created_at"]),
        )
        
        price = None
        if price_data:
            price = SubscriptionPrice(
                id=UUID(price_data["id"]),
                plan_id=UUID(price_data["plan_id"]),
                unit_amount=price_data["unit_amount"],
                currency=price_data.get("currency", "eur"),
                recurring_interval=price_data.get("recurring_interval"),
            )
        
        return SubscriptionWithPlan(
            id=UUID(data["id"]),
            user_id=UUID(data["user_id"]),
            plan_id=UUID(data["plan_id"]),
            status=SubscriptionStatus(data.get("status", "active")),
            current_period_start=datetime.fromisoformat(data["current_period_start"]) if data.get("current_period_start") else None,
            current_period_end=datetime.fromisoformat(data["current_period_end"]) if data.get("current_period_end") else None,
            created_at=datetime.fromisoformat(data["created_at"]),
            plan=plan,
            price=price,
        )
```

## Système de partage

### Concept

Le système de partage permet aux utilisateurs de créer des liens publics pour partager leurs ressources. Chaque partage a :
- Un token unique
- Un compteur de vues
- Une option publique/privée
- Une date d'expiration optionnelle

### Implémentation

```python
class ResourceService:
    async def create_share(
        self, user_id: UUID, resource_id: UUID, is_public: bool = True
    ) -> ShareResponse:
        """Create a shareable link for a resource."""
        # Vérifier la limite de partages
        check = await entitlement_service.check_limit(user_id, "shares_per_month")
        if not check.allowed:
            raise ValueError(f"Share limit reached. {check.message}")
        
        # Générer un token unique
        share_token = secrets.token_urlsafe(16)
        
        # Créer le partage
        result = self.db.table("resource_shares").insert({
            "resource_id": str(resource_id),
            "user_id": str(user_id),
            "share_token": share_token,
            "is_public": is_public,
        }).execute()
        
        if not result.data:
            raise ValueError("Failed to create share")
        
        # Incrémenter l'usage
        await entitlement_service.increment_usage(user_id, "shares_per_month")
        
        # Générer l'URL de partage
        share_url = f"https://yourapp.com/share/{share_token}"
        
        return ShareResponse(
            share_token=share_token,
            share_url=share_url,
        )

    async def get_share_by_token(self, share_token: str) -> Optional[SharePublic]:
        """Get a shared resource by token (public endpoint)."""
        result = self.db.table("resource_shares").select(
            "*, resources(title, content)"
        ).eq("share_token", share_token).eq("is_public", True).single().execute()
        
        if not result.data:
            return None
        
        row = result.data
        resource_data = row.get("resources", {}) or {}
        
        # Incrémenter le compteur de vues
        self.db.table("resource_shares").update({
            "views_count": row["views_count"] + 1
        }).eq("id", row["id"]).execute()
        
        return SharePublic(
            share_token=row["share_token"],
            resource_title=resource_data.get("title"),
            resource_content=resource_data.get("content"),
            views_count=row["views_count"] + 1,
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    async def list_user_shares(self, user_id: UUID) -> list[Share]:
        """List all shares created by a user."""
        result = self.db.table("resource_shares").select("*").eq("user_id", str(user_id)).order("created_at", desc=True).execute()
        
        shares = []
        for row in result.data or []:
            shares.append(Share(
                id=UUID(row["id"]),
                resource_id=UUID(row["resource_id"]),
                user_id=UUID(row["user_id"]),
                share_token=row["share_token"],
                views_count=row["views_count"],
                is_public=row["is_public"],
                created_at=datetime.fromisoformat(row["created_at"]),
            ))
        
        return shares

    async def delete_share(self, user_id: UUID, share_token: str) -> bool:
        """Delete a share."""
        result = self.db.table("resource_shares").delete().eq("user_id", str(user_id)).eq("share_token", share_token).execute()
        return len(result.data or []) > 0
```

### Router pour les partages

```python
@router.post("/resources/{resource_id}/share", response_model=ShareResponse)
async def share_resource(
    resource_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create a shareable link for a resource.
    Returns a unique token and URL for sharing.
    """
    try:
        return await resource_service.create_share(user_id, resource_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/share/{share_token}", response_model=SharePublic)
async def get_public_share(share_token: str):
    """
    Get a shared resource by token.
    Public endpoint - no authentication required.
    Increments view count.
    """
    share = await resource_service.get_share_by_token(share_token)
    if not share:
        raise HTTPException(status_code=404, detail="Share not found")
    return share

@router.get("/me/shares", response_model=list[Share])
async def list_my_shares(user_id: UUID = Depends(get_current_user_id)):
    """List all shares created by the user."""
    return await resource_service.list_user_shares(user_id)

@router.delete("/shares/{share_token}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_share(
    share_token: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """Delete a share."""
    success = await resource_service.delete_share(user_id, share_token)
    if not success:
        raise HTTPException(status_code=404, detail="Share not found")
    return None
```

## Gestion des listes avec pagination

### Pattern de pagination

```python
class ResourceService:
    async def list_user_resources(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> ResourcesListResponse:
        """List user's resources with pagination."""
        offset = (page - 1) * page_size
        
        # Récupérer les ressources
        result = self.db.table("resources").select(
            "id, title, created_at"
        ).eq("user_id", str(user_id)).order("created_at", desc=True).range(offset, offset + page_size - 1).execute()
        
        # Compter le total
        count_result = self.db.table("resources").select(
            "id", count="exact"
        ).eq("user_id", str(user_id)).execute()
        total = count_result.count or 0
        
        resources = []
        for row in result.data or []:
            resources.append(ResourceListItem(
                id=UUID(row["id"]),
                title=row["title"],
                created_at=datetime.fromisoformat(row["created_at"]),
            ))
        
        return ResourcesListResponse(
            resources=resources,
            total=total,
            page=page,
            page_size=page_size,
            has_more=offset + page_size < total,
        )
```

### Router avec pagination

```python
@router.get("/me/resources", response_model=ResourcesListResponse)
async def list_my_resources(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    List user's resources with pagination.
    """
    return await resource_service.list_user_resources(user_id, page, page_size)
```

## Guide de reproduction

### Étape 1 : Structure de base

```
mon_projet/
├── api/
│   ├── __init__.py
│   ├── main.py
│   └── routers/
│       ├── __init__.py
│       └── auth.py
└── app/
    └── services/
        ├── __init__.py
        ├── auth.py
        ├── models.py
        └── user_service.py
```

### Étape 2 : Configuration FastAPI

```python
# api/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="My API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Étape 3 : Créer un router

```python
# api/routers/auth.py
from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

router = APIRouter()

class SignUpRequest(BaseModel):
    email: EmailStr
    password: str

@router.post("/auth/signup")
async def sign_up(request: SignUpRequest):
    # Logique ici
    return {"message": "User created"}
```

### Étape 4 : Créer un service

```python
# app/services/user_service.py
from typing import Optional
from uuid import UUID

class UserService:
    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_database_client()
        return self._db

    async def get_profile(self, user_id: UUID) -> Optional[dict]:
        result = self.db.table("user_profiles")...
        return result.data

# Singleton
user_service = UserService()
```

### Étape 5 : Authentification

```python
# app/services/auth.py
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from uuid import UUID

security = HTTPBearer()

async def get_current_user_id(
    credentials = Depends(security),
) -> UUID:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Valider le token
    token = credentials.credentials
    # ... validation
    
    return UUID(user_id)
```

### Étape 6 : Modèles Pydantic

```python
# app/services/models.py
from pydantic import BaseModel
from uuid import UUID
from datetime import datetime

class UserProfileBase(BaseModel):
    username: Optional[str] = None

class UserProfile(UserProfileBase):
    id: UUID
    email: str
    created_at: datetime
```

### Étape 7 : Connecter le router au service

```python
# api/routers/users.py
from fastapi import APIRouter, Depends
from app.services.auth import get_current_user_id
from app.services.user_service import user_service

router = APIRouter()

@router.get("/me")
async def get_me(user_id: UUID = Depends(get_current_user_id)):
    return await user_service.get_profile(user_id)
```

### Étape 8 : Enregistrer le router

```python
# api/main.py
from api.routers import users

app.include_router(users.router, prefix="/api/v1", tags=["users"])
```

## Patterns avancés

### 1. Gestion des erreurs

```python
from fastapi import HTTPException

try:
    result = await service.operation()
except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))
except NotFoundError:
    raise HTTPException(status_code=404, detail="Not found")
```

### 2. Pagination

```python
@router.get("/items")
async def list_items(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    offset = (page - 1) * page_size
    items = await service.list_items(offset, page_size)
    return {"items": items, "page": page, "page_size": page_size}
```

### 3. Endpoints publics vs authentifiés

```python
# Public
@router.get("/plans")
async def list_plans():
    return await service.list_plans()

# Authentifié
@router.get("/me/plans")
async def get_my_plans(user_id: UUID = Depends(get_current_user_id)):
    return await service.get_user_plans(user_id)
```

### 4. Endpoints admin

```python
@router.get("/admin/users")
async def list_users(admin_id: UUID = Depends(get_current_admin_id)):
    return await service.list_all_users()
```

### 5. Partage de ressources

```python
# Créer un partage
@router.post("/items/{item_id}/share")
async def share_item(
    item_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
):
    return await service.create_share(user_id, item_id)

# Accéder au partage (public)
@router.get("/share/{token}")
async def get_public_share(token: str):
    return await service.get_share_by_token(token)
```

## Exemple complet : Créer un nouveau module

### 1. Créer le modèle

```python
# app/services/models.py
class ItemBase(BaseModel):
    title: str
    content: str

class Item(ItemBase):
    id: UUID
    user_id: UUID
    created_at: datetime
```

### 2. Créer le service

```python
# app/services/item_service.py
class ItemService:
    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_database_client()
        return self._db

    async def create_item(self, user_id: UUID, data: ItemCreate) -> Item:
        result = self.db.table("items").insert({
            "user_id": str(user_id),
            "title": data.title,
            "content": data.content,
        }).execute()
        return self._parse_item(result.data[0])

    def _parse_item(self, data: dict) -> Item:
        return Item(
            id=UUID(data["id"]),
            user_id=UUID(data["user_id"]),
            title=data["title"],
            content=data["content"],
            created_at=datetime.fromisoformat(data["created_at"]),
        )

item_service = ItemService()
```

### 3. Créer le router

```python
# api/routers/items.py
from fastapi import APIRouter, Depends
from uuid import UUID
from app.services.auth import get_current_user_id
from app.services.item_service import item_service
from app.services.models import Item, ItemCreate

router = APIRouter()

@router.post("/items", response_model=Item)
async def create_item(
    data: ItemCreate,
    user_id: UUID = Depends(get_current_user_id),
):
    return await item_service.create_item(user_id, data)

@router.get("/items", response_model=list[Item])
async def list_items(user_id: UUID = Depends(get_current_user_id)):
    return await item_service.list_user_items(user_id)
```

### 4. Enregistrer le router

```python
# api/main.py
from api.routers import items

app.include_router(items.router, prefix="/api/v1", tags=["items"])
```

## Workflow complet Features → Plans

```
1. Créer une feature
   ↓
2. Assigner la feature aux plans avec différentes valeurs
   ↓
3. Les utilisateurs héritent automatiquement de la valeur de leur plan
   ↓
4. Optionnel : Accorder des overrides pour des cas spéciaux
   ↓
5. Le système résout automatiquement la valeur effective
   ↓
6. Utiliser dans le code pour vérifier les permissions/limites
```

## Conclusion

Cette architecture offre :

- **Modularité** : Chaque module est indépendant
- **Scalabilité** : Facile d'ajouter de nouveaux endpoints
- **Maintenabilité** : Code organisé et documenté
- **Sécurité** : Authentification et autorisation intégrées
- **Type safety** : Validation automatique avec Pydantic
- **Flexibilité** : Système de features/plans/overrides puissant
- **Réutilisabilité** : Applicable à n'importe quel projet

Pour reproduire cette architecture, suivez les étapes dans l'ordre et adaptez selon vos besoins spécifiques. Tous les exemples sont génériques et peuvent être adaptés à votre domaine métier.
