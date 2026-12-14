# SAP access rules

| Rule | Why |
|---|---|
| Plant-approved file exports first (SAP report output, Excel/CSV) | No integration project before value is shown |
| Read-only OData / released CDS views later, technical user, least privilege | The supported interface on S/4HANA |
| ECC: standard OData, read-only RFC/BAPI, or scheduled export | Same idea on older systems |
| **Never direct HANA SQL** | The HANA runtime licence forbids third-party direct database access; SAP Note 3255746 restricts ODP-RFC for third parties |
| No client data model needed | SAP standard tables are the model; the discovery scan finds what differs (notification types, catalogs, Z fields, lot link) |
| Every staged row keeps plant_id, source_system, extract_ts and its source key | So the evidence checker can re-fetch it |

Needs an SAP QM/PP functional advisor at each plant onboarding: notification types (TQ80), catalogs
(QPCD/QPCT), Z fields, ECC vs S/4, and getting the extract route approved by the plant's SAP team.
