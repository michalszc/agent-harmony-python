# Core concepts

A field stores one agent per cell and keeps a reference to each placed Python
object. The agent can carry any model state. Use the field to query its
position and change its spatial membership.

A schedule runs Python agent or batch targets through the native event queue.
Individual events suit agents with different activity times. Batch targets
can read native snapshots, apply rules in Python, and submit simultaneous
updates through the field.

See the [API reference](../reference/index.md) for method and lifetime details.
