# Local state primitives

Owner: team/foundation. Shared, platform-independent filesystem JSON locking and process identity providers. No business modules, platform adapters, credentials, HTTP clients or workflow policy belong here.

`json_records.update_json` preserves process locking, atomic replace and durable flush. `processes` reports running/stopped/unknown using PID and creation time; unknown is never proof of termination. `infra.foundation.local_json` and `adapters.platform_browser.state` retain compatibility exports. Consumers may inject the callable Ports instead of the default providers.
