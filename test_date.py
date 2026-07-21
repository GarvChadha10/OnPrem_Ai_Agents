from datetime import datetime, timezone
import dateutil.parser

now = datetime.now(timezone.utc)
dt = dateutil.parser.parse("2026-07-01T09:41:29.679068+00:00")
print("now:", now)
print("dt:", dt)
print("diff:", (now - dt).days)
