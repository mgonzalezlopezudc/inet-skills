# IEEE 802.11 LLDB breakpoint targets

Use `inet-lldb-debugging` to launch LLDB. Match breakpoints to the first disputed transition.

* Queue insertion, QoS classification, and head-of-line selection.
* Channel-access request/grant; backoff start, freeze, resume, and expiration.
* Physical carrier-sense or NAV state changes.
* RTS/CTS/ACK/Block Ack selection, construction, reception, and timeout.
* Retry counter, contention window, retry-limit drop, and duplicate removal.
* Fragmentation, aggregation, deaggregation, and reordering-window updates.
* PHY transmission construction, reception attempt, SNIR/error decision, and radio-state change.
* Scan, authentication, association, roaming, and AP forwarding state changes.

```sh
rg -n 'startBackoff|channelAccess|updateNav|retry|drop|computeReception|isReceptionSuccessful|associate|authenticate|BlockAck|aggregate|fragment' \
  src/inet
```

Condition repeated stops on TA/RA, TID, sequence/fragment, or the simulation event number. Compare exchange state before and after the decision.
