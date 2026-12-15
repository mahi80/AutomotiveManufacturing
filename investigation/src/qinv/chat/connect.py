"""The standard answer to "how do we connect this to our real systems?" Kept in one place so the
chatbot, the docs and the sales team say the same thing."""

CONNECT_ANSWER = """Read-only, in three steps, and nothing is ever written back to SAP, Ignition or the machines.

1. Start with files your SAP team already produces. Exports of quality notifications, inspection lots and usage decisions, batches, order confirmations, goods movements and deliveries (QMEL, QALS/QAVE, MCH1, AFRU, MSEG, LIPS) as Excel or CSV. No system connection is needed for a pilot.
2. Later, a read-only technical user on SAP's supported interfaces: released CDS views / OData on S/4HANA, or standard OData or read-only RFC on ECC. We never read the HANA database directly; SAP's licence and its rules for third-party access rule that out.
3. Machine data from Ignition, where the plant runs it: an MQTT Sparkplug B subscription, a read-only WebDev endpoint, or the tag historian's database with written permission. It feeds the same records and the 3D twin.

You do not need an enterprise data model. SAP's standard tables are the model: a discovery scan reads your notification types, code catalogs, custom Z fields and lot links in about a day, and your quality engineer approves the mapping before anything is used. Each answer cites the exact record it came from, and an engineer approves every 8D.

Data can stay with you: a hosted pilot on de-identified records, or a private deployment for larger plants. Our target is set-up in four weeks or less per plant; that is a target, not yet a measured result."""
