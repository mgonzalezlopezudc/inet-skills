---
name: inet-packet-tag-debugging
description: Debug INET Packet, Chunk, and tag behavior. Use for ownership, encapsulation, decapsulation, dispatch, request/indication tags, region tags, header chunks, metadata propagation, duplication, or pop/peek operations. Trace absent or changed metadata across INET modules, MAC/PHY, and IEEE 802.11 paths.
---

# Debug packets, chunks, and tags

Read the active checkout's packet anatomy and simulation diagnosis guidance. [Project guidance discovery](../../references/project-guidance-discovery.md)

Trace the last correct and first incorrect states by packet identity. Check whether the consumer expects serialized header data, a region tag, or a packet-level request, indication, or protocol tag. Compare visible data offsets and tag ranges before and after the operation, especially across wrapping, duplication, fragmentation, and aggregation. `peek` preserves the visible data offsets. `pop` advances the corresponding offset, and `trim` removes data outside the visible range.

Use targeted logs or LLDB for internal tags and PCAP for serialized headers. Include the ownership transfer or chunk replacement where it accounts for the divergence.
