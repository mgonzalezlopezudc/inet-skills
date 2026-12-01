# Wide mechanical changes

Use this procedure for a repeated transformation with an independently checkable behavior invariant. Examples include a collision-free rename, configuration-key migration with identical effective values, and regeneration with unchanged semantics.

Before editing, identify authoritative inputs, generated and consuming files, the old-to-new mapping, and excluded collisions. If the change alters a caller contract, wire encoding, or effective NED/INI selection, use the semantic contract in the main skill.

Regenerate outputs from the edited inputs. Search the scoped tree for both forms and account for intended remnants. Independently check the invariant using generated-metadata drift, an exact inventory, a configuration dump, or a serializer round trip as applicable. Run focused verification for affected consumers. A changed fingerprint, registration set, or packet exchange requires revisiting the behavior-preserving claim.

Record the invariant, exclusions, checks, and any unverified consumers.
