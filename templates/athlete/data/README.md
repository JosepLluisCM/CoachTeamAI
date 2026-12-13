# data/ — datos de Garmin

**La escribe solo el script de sincronización** (`scripts/garmin_data.py sync`). No se toca a mano. Empieza vacía.

```
raw/daily/<año>/<fecha>/*.json             ← métricas del día (sueño, HRV, FC, body battery, estrés…)
raw/activities/<año>/<fecha>_<id>/         ← cada actividad: endpoints + original.zip (FIT)
raw/profile/<fecha>/                       ← perfil, zonas, umbrales
raw/scheduled/<AAAA-MM>.json               ← entrenos programados
normalized/{daily,activities,profile}.csv  ← resúmenes limpios (columnas en scripts/garmin_fields.py)
COVERAGE.md                                ← qué campos se leen y cuáles faltan
state.json                                 ← hasta dónde se ha sincronizado
```

Detalle: `system/TEAM.md` §8.
