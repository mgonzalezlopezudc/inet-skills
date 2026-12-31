"""Additional archive editions keyed by the exact source filename.

Values are document ID, title, edition and SHA-256 of the original bytes.
"""

import hashlib
import json
import re
from html.parser import HTMLParser


# A review applies to the exact PDF and its complete ordered set of ambiguous
# headings. Changing even one heading or offset requires a fresh review.
HEADING_REVIEWS = {
    "ieee80211-2020": "8977444f5574cd7a264b43d64b7ad481b59e12420010fc5e0fde11100d7666c7",
    "ieee80211-2024": "9fa1ec3d6ef060b14d14f995e9a482ef94fd4ddefaf7b9c5426594bcf6729903",
    "ieee80211be-2024": "b6e9aeeae6113118c42a3b4b277b363112c5d7040a39ec3373ab2d25ba552da6",
    "ieee8021q-2022": "3fc3789abe7368642dd89852acb135529f0f3a45156f258696f527140bc02d09",
}


def heading_review(document_id, source_sha256, rows):
    """Classify a verified set of ambiguous candidates in source order."""
    snapshot = json.dumps([source_sha256, [tuple(row) for row in rows]]).encode()
    if hashlib.sha256(snapshot).hexdigest() != HEADING_REVIEWS.get(document_id):
        return []

    def disposition(row):
        key = document_id, row["label"], row["pdf_page_start"]
        if key == ("ieee80211-2020", "E.2", 4126) and row["start_offset"] == 15642138:
            return "prose"  # The sentence immediately following the heading.
        if key == ("ieee80211be-2024", "4", 519):
            return "prose"  # Wrapped end of "State 4."
        if key == ("ieee80211be-2024", "36.3.13", 684):
            return "diagram"
        # The HCCA checklist continues with QP6, repeating the heading.
        if key == ("ieee80211-2024", "B.4.14", 4928):
            return "continuation"
        if row["kind"] == "table" and row["title"].endswith("(continued)"):
            return "continuation"
        return "heading"

    return [dict(row, disposition=disposition(row)) for row in rows]


class PublisherHTML(HTMLParser):
    """Keep block boundaries and record the actual heading lines, excluding navigation."""

    blocks = {"p", "div", "br", "li", "tr", "section", "pre", "dt", "dd"}
    skip = {"head", "style", "script", "nav", "noscript"}
    headings = {"h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__()
        self.ignored = 0
        self.lines = []
        self.buffer = []
        self.labels = {}

    def flush(self, heading=False):
        line = " ".join("".join(self.buffer).split())
        self.buffer.clear()
        if line:
            self.lines.append(line)
            match = re.fullmatch(r"(\d+(?:\.\d+)*)\.? +(.+)", line)
            if heading and match:
                self.labels[1, len(self.lines)] = match.groups()

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.ignored += 1
        elif tag in self.blocks or tag in self.headings:
            self.flush()
        elif tag in ("td", "th"):
            self.buffer.append(" ")

    def handle_endtag(self, tag):
        if tag in self.skip:
            self.ignored = max(0, self.ignored - 1)
        elif tag in self.blocks or tag in self.headings:
            self.flush(tag in self.headings)

    def handle_data(self, data):
        if not self.ignored:
            self.buffer.append(data)


def html_text(path):
    parser = PublisherHTML()
    encoding = "cp1252" if path.name.startswith(("mqtt-", "itu-r-")) else "utf-8"
    parser.feed(path.read_text(encoding=encoding))
    parser.close()
    parser.flush()
    return [(1, "\n".join(parser.lines))], parser.labels


BOOKMARK_PREFIXES = ("autosar-", "etsi-", "nxp-", "ts001-")


def bookmark_lines(key, pages, bookmarks):
    """Only accept a label on its bookmarked page, using the title to break ties."""
    by_page = {page: text.splitlines() for page, text in pages}
    labels = {}
    for page, title in bookmarks:
        if key.startswith("itu-") and not title.startswith("APPENDIX "):
            continue
        match = re.fullmatch(r"((?:Annex |APPENDIX )?(?:[A-Z]|\d+[A-Za-z]?)(?:\.\d+[A-Za-z]?)*)[.:]? +(.+)", title)
        if not match or page not in by_page:
            continue
        prefix, caption = match.groups()
        label = prefix.removeprefix("Annex ").removeprefix("APPENDIX ")
        anchor = re.compile(r"^" + re.escape(prefix) + r"[.:]?(?:\s+(\S.*))?$")
        hits = []
        for number, line in enumerate(by_page[page], 1):
            line = line.strip()
            if key.startswith("ts001-"):
                line = re.sub(r"^\d+ +", "", line)
            hit = anchor.match(line)
            if hit and "..." not in line:
                hits.append((number, " ".join((hit[1] or "").split())))
        if len(hits) > 1:
            hits = [(n, text) for n, text in hits if text and (caption.startswith(text) or text.startswith(caption))]
        if len(hits) == 1:
            labels[page, hits[0][0]] = (label, hits[0][1] if "??" in caption and hits[0][1] else caption)
    return labels


def heading_lines(key, pages):
    """Map physical page and line to label and title for the pinned layouts."""
    labels = {}
    for page, text in pages:
        lines = text.splitlines()
        for number, line in enumerate(lines, 1):
            if "..." in line or ". . ." in line:
                continue
            match = None
            if key == "rfc768":
                if number < len(lines) and line and re.fullmatch("-+", lines[number]):
                    labels[page, number] = (line.lower().replace(" ", "-"), line)
            elif key.startswith("rfc"):
                # The OSCORE packet diagram has numbered steps in column one.
                if "|" not in line:
                    match = re.fullmatch(r"(?:Appendix )?((?:[A-Z]|\d+)(?:\.\d+)*)\. +(\S.*)", line)
            elif key.startswith("rp002-"):
                # The first column holds a running line number.
                match = re.fullmatch(r" *\d+ +([1-9](?:\.\d+)*) +([A-Z].*)", line)
            elif key.startswith("mqtt-sn-") and page >= 4:
                match = re.fullmatch(r"([1-7](?:\.\d+)*) {2,}(\S.*)", line)
            elif key.startswith("bosch-"):
                match = re.fullmatch(r"(\d+(?:\.\d+)*) +([A-Z].*)", line)
                if match:
                    # CAN 2.0 Parts A and B restart their clause numbering.
                    labels[page, number] = (("A-" if page < 35 else "B-") + match[1], match[2])
                    continue
            if match:
                labels[page, number] = (match[1], " ".join(match[2].split()))
    return labels


EDITIONS = {
    "AUTOSAR_CP_SWS_CANNetworkManagement-R24-11.pdf": (
        "autosar-cannm-r24-11", 'AUTOSAR CANNetworkManagement', "R24-11",
        "15aca3c465e5a299603bbef9d8b1cacb5cfa2b25e1d1344b72367dbc4d59ce5b",
    ),
    "AUTOSAR_CP_SWS_SecureOnboardCommunication-R24-11.pdf": (
        "autosar-secoc-r24-11", 'AUTOSAR SecureOnboardCommunication', "R24-11",
        "2cfc51ca412b2445e6e50838672a52a93e31679e6762ff7039a212a5d22f277c",
    ),
    "AUTOSAR_CP_SWS_UDPNetworkManagement-R24-11.pdf": (
        "autosar-udpnm-r24-11", 'AUTOSAR UDPNetworkManagement', "R24-11",
        "f791b7afbdf4334e8b0786e5244f0f4e2e1b81e47147527cfe41baedaad1f0df",
    ),
    "AUTOSAR_PRS_SOMEIPServiceDiscoveryProtocol-R24-11.pdf": (
        "autosar-someip-sd-r24-11", 'AUTOSAR SOMEIPServiceDiscoveryProtocol', "R24-11",
        "b32141ff49a4f613b9c6238af50f6a9d9896f2fa96711d707de6ae701db4c596",
    ),
    "LINKTYPE_CAN_SOCKETCAN.html": (
        "linktype-can-socketcan", 'LINKTYPE_CAN_SOCKETCAN', "snapshot",
        "b20e44c1fc0552743fac4efee69cd7c981c389525f4d302e67200a9ace8d3593",
    ),
    "RP002-1.0.4.pdf": (
        "rp002-1.0.4", 'LoRaWAN Regional Parameters', "1.0.4",
        "e0c7257113ca2dd59d66852973aaaf8f205200cf26d78edd18ed1a2aa1181897",
    ),
    "TS001-1.0.4.pdf": (
        "ts001-1.0.4", 'LoRaWAN L2 Specification', "1.0.4",
        "d193a4124e984bdfd608a920d7a428b62cbe717171e6fb7e066ab482baad75a5",
    ),
    "bosch-can-spec-2.0.pdf": (
        "bosch-can-spec-2.0", 'Bosch CAN Specification', "2.0",
        "99358a5d42cfeb6f576e532e38953abcbfddc0a8e587c0ad5ae9814e29b28927",
    ),
    "core-5.4-attribute-protocol--att-.html": (
        "bluetooth-5.4-att", 'Bluetooth Core 5.4 Attribute Protocol', "5.4",
        "22999e85c3fb0644a90f870b4829dd458d1c8f4c6c19bc71a343ae5d78e70d20",
    ),
    "core-5.4-generic-access-profile.html": (
        "bluetooth-5.4-gap", 'Bluetooth Core 5.4 Generic Access Profile', "5.4",
        "1d53c78b03690f44d487f78782a4e93d1009ca9107d7074481b372ac726bcb41",
    ),
    "core-5.4-generic-attribute-profile--gatt-.html": (
        "bluetooth-5.4-gatt", 'Bluetooth Core 5.4 Generic Attribute Profile', "5.4",
        "41593bba2868d3ea3717bba8d14d28c1f621f714f2cab4299a846c80bbaf4f54",
    ),
    "core-5.4-link-layer.html": (
        "bluetooth-5.4-ll", 'Bluetooth Core 5.4 Link Layer Specification', "5.4",
        "fa3542675e761452fb306be289f25fc7eb67dd14346eaf0afbba6d7e6058e3d1",
    ),
    "core-5.4-logical-link-control-and-adaptation-protocol-specification.html": (
        "bluetooth-5.4-l2cap", 'Bluetooth Core 5.4 Logical Link Control and Adaptation Protocol', "5.4",
        "0d984a424479458ae617b1d75e8e7fdeed7c970ab40de66a131fecaa8366c8d7",
    ),
    "itu-r-m1371-6-contents.html": (
        "itu-r-m1371-6-contents", 'ITU-R M.1371-6 Table of Contents', "02/2026",
        "3c954230bfe9a65fbd5551c091f7d5bd3bd789ed1c4dd56c1b9ef83b8e071add",
    ),
    "linux-can-isotp.h": (
        "linux-can-isotp", 'linux-can-isotp', "snapshot",
        "ff246ad08aa3b14ee0d50e0763e6194c0dfaceec3441b66dca868b4d9b62a4f3",
    ),
    "linux-can.h": (
        "linux-can", 'linux-can', "snapshot",
        "a1310c74795f8ac717f4d21653bc26c3f4764586859bf2d54ff92c5d5ece8811",
    ),
    "linux-iso15765-2.rst": (
        "linux-iso15765-2", 'linux-iso15765-2', "snapshot",
        "99dffb1ca0b44f7edc5d5217511d10768303c9f1732d5b5ad7ce20006404351a",
    ),
    "linux-socketcan-can.rst": (
        "linux-socketcan-can", 'linux-socketcan-can', "snapshot",
        "41366d858abae049fe0735a305c6b138059082c90d11dfdaf55f05c9a670a1f7",
    ),
    "lwm2m-1.2.2-core.html": (
        "lwm2m-1.2.2-core", 'OMA Lightweight M2M Core', "1.2.2",
        "6fddd33520036700023e2c7e0b4574de849232a9e5648c44d02fb2202a05a35e",
    ),
    "lwm2m-1.2.2-transport.html": (
        "lwm2m-1.2.2-transport", 'OMA Lightweight M2M Transport', "1.2.2",
        "f0b066e7823207f595e39c8904a22fcdced9dee7b8a5a3454bc1d204d5b59d59",
    ),
    "mqtt-sn-v1.2.pdf": (
        "mqtt-sn-v1.2", 'MQTT for Sensor Networks', "1.2",
        "6a74113800a2869cad7e76058a892d55b7b4fb3d21cd2f451ade802e91eedcc3",
    ),
    "mqtt-v3.1.1-os.html": (
        "mqtt-v3.1.1-os", 'MQTT Version 3.1.1', "3.1.1",
        "5ee3be2571a184beeab24b82aa332bf5c79e31c3d054d3af66a84bbd813895b0",
    ),
    "mqtt-v5.0-os.html": (
        "mqtt-v5.0-os", 'MQTT Version 5.0', "5.0",
        "16f24e2b021d86b3bbb2b39c8b5ee134b3d39f69320ba61d3c07a38af74e696c",
    ),
    "nxp-tja1081.pdf": (
        "nxp-tja1081", 'NXP TJA1081', "5",
        "54b2388e84213b06c8e35489238623d82872bb80284fae48bf1a740fc8cb9ff4",
    ),
    "nxp-tja1085.pdf": (
        "nxp-tja1085", 'NXP TJA1085', "2",
        "e9c9c9fb6e7843136e59688e76f368f56a49be4a7f3eb8800153ab283c0931d2",
    ),
    "rfc1191.txt": (
        "rfc1191", 'RFC 1191 Path MTU Discovery', "November 1990",
        "3de7c2cb99832c6d1929f9f918172865831848f77e8ab585488125581afa6b68",
    ),
    "rfc1662.txt": (
        "rfc1662", 'RFC 1662 PPP in HDLC-like Framing', "July 1994",
        "97fc11c5117461af5bdb8f3076f8d2e4d52c81935ab144cd4f50cb41e3aef2c1",
    ),
    "rfc4279.txt": (
        "rfc4279", 'RFC 4279 Pre-Shared Key Ciphersuites for Transport Layer Security (TLS)', "December 2005",
        "448e6ccacec7f2430e039d1551a828235c3506228ead65a7a900c2d80efa8656",
    ),
    "rfc4443.txt": (
        "rfc4443", 'RFC 4443 Internet Control Message Protocol (ICMPv6) for the Internet Protocol Version 6 (IPv6) Specification', "March 2006",
        "f20d1de8878e1142000bfeaa3ad1b0540fab7653a395cf7b07e81d2da2f650bf",
    ),
    "rfc4861.txt": (
        "rfc4861", 'RFC 4861 Neighbor Discovery for IP version 6 (IPv6)', "September 2007",
        "1a4309c117d765a7c0edfcb2297fc90c3c09f0fcae255f15e53b20748bcc09fb",
    ),
    "rfc4862.txt": (
        "rfc4862", 'RFC 4862 IPv6 Stateless Address Autoconfiguration', "September 2007",
        "6d3d2af5d2f6c9109b4ebd038ff7a6cec56771bbb0b5d8bd520357e03f097aa2",
    ),
    "rfc4944.txt": (
        "rfc4944", 'RFC 4944 Transmission of IPv6 Packets over IEEE 802.15.4 Networks', "September 2007",
        "2a1d639aa85e37d860f4c1e535865cdcc3dfc9f48518a2fcc922b3b18ce78c63",
    ),
    "rfc5077.txt": (
        "rfc5077", 'RFC 5077 Transport Layer Security (TLS) Session Resumption without Server-Side State', "January 2008",
        "e9f9cb247c4930a773dadf87b4cedf06cad9bbeec5e364d08fd5a83f678817ef",
    ),
    "rfc5246.txt": (
        "rfc5246", 'RFC 5246 The Transport Layer Security (TLS) Protocol Version 1.2', "August 2008",
        "2ebe1b8e651696aeacc8ab3848bedb465505737901ea3b691acf40c392958feb",
    ),
    "rfc5288.txt": (
        "rfc5288", 'RFC 5288 AES Galois Counter Mode (GCM) Cipher Suites for TLS', "August 2008",
        "f68375c3f1948802240ca5b21f3aa44311ea02f877e4e240d1fc70927ecf1307",
    ),
    "rfc5487.txt": (
        "rfc5487", 'RFC 5487 Pre-Shared Key Cipher Suites for TLS with SHA-256/384 and AES Galois Counter Mode', "March 2009",
        "f02293e7bcf5784fb98e1a0c9fcd98f9fae9cc8bd1a854add965cfd5ebd50d26",
    ),
    "rfc5705.txt": (
        "rfc5705", 'RFC 5705 Keying Material Exporters for Transport Layer Security (TLS)', "March 2010",
        "29c829cbdf29f4f6a1a0f59eacddf0503bfa67c22af28f127e25b502b3eb2c7a",
    ),
    "rfc5746.txt": (
        "rfc5746", 'RFC 5746 Transport Layer Security (TLS) Renegotiation Indication Extension', "February 2010",
        "fb894a464bffd123ef7be802b63d7309b7af2bc34091683873c311556de2036d",
    ),
    "rfc6066.txt": (
        "rfc6066", 'RFC 6066 Transport Layer Security (TLS) Extensions: Extension Definitions', "January 2011",
        "6a33cceaa5e1b6518923d9d04ffaa738bad0417806b3c94a995484e140f5cbc0",
    ),
    "rfc6083.txt": (
        "rfc6083", 'RFC 6083 Datagram Transport Layer Security (DTLS) for Stream Control Transmission Protocol (SCTP)', "January 2011",
        "55b40b9a938176c2981b037d2ed8d7e7fca28144212422bea243d4120df5d8c0",
    ),
    "rfc6206.txt": (
        "rfc6206", 'RFC 6206 The Trickle Algorithm', "March 2011",
        "a38faf4084395f992b8fd2f7e07d5da22184f7251a55287a387a3c9a25337d47",
    ),
    "rfc6282.txt": (
        "rfc6282", 'RFC 6282 Compression Format for IPv6 Datagrams over IEEE 802.15.4-Based Networks', "September 2011",
        "a3b46845b7223dff27bb78c1c094caa1a6ffdc1f87ec17b8ff905c4aedc4a7f2",
    ),
    "rfc6347.txt": (
        "rfc6347", 'RFC 6347 Datagram Transport Layer Security Version 1.2', "January 2012",
        "16c851f2ee94586e653566cc3276c6c58256f0b54f3331a68784a6d55357104b",
    ),
    "rfc6520.txt": (
        "rfc6520", 'RFC 6520 Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS) Heartbeat Extension', "February 2012",
        "c91107dd629722b8bd9b5a03ae9493d33f7ea0930d3aab3b2e081e8d2946c44d",
    ),
    "rfc6550.txt": (
        "rfc6550", 'RFC 6550 RPL: IPv6 Routing Protocol for Low-Power and Lossy Networks', "March 2012",
        "2c09f5945d6dbba4b69203a826121150c0cff1748d10f22c5a75060e53f5cb82",
    ),
    "rfc6551.txt": (
        "rfc6551", 'RFC 6551 Routing Metrics Used for Path Calculation in Low-Power and Lossy Networks', "March 2012",
        "36b4fe78096b5dd9003b7274cfb969c439bae04dabd5efcb30c2488603e51cac",
    ),
    "rfc6552.txt": (
        "rfc6552", 'RFC 6552 Objective Function Zero for the Routing Protocol for Low-Power and Lossy Networks (RPL)', "March 2012",
        "85fcc21f8f661e9dc4f9b1ac04219003cf4bce463fdbf33fdfdc523497055bc4",
    ),
    "rfc6553.txt": (
        "rfc6553", 'RFC 6553 The Routing Protocol for Low-Power and Lossy Networks (RPL) Option for Carrying RPL Information in Data-Plane Datagrams', "March 2012",
        "bfa1a9bb91ccb813b80139b771846d1005c7b369361d98267a0b78daf45f8fb1",
    ),
    "rfc6554.txt": (
        "rfc6554", 'RFC 6554 An IPv6 Routing Header for Source Routes with the Routing Protocol for Low-Power and Lossy Networks (RPL)', "March 2012",
        "f420039074dca4b75f0c978cc36af9771ee461241487455dc934be4139635180",
    ),
    "rfc6690.txt": (
        "rfc6690", 'RFC 6690 Constrained RESTful Environments (CoRE) Link Format', "August 2012",
        "ded9aa53ed2b8266d0b296fb9fa5b468a4ef0701849f0faf2540eb236a4c4ced",
    ),
    "rfc6719.txt": (
        "rfc6719", 'RFC 6719 The Minimum Rank with Hysteresis Objective Function', "September 2012",
        "e0d71ba04db12930533b94ac5a420d7a33661a31016d19c31d1261851e9852ad",
    ),
    "rfc6762.txt": (
        "rfc6762", 'RFC 6762 Multicast DNS', "February 2013",
        "ede39b2b619d188d0920ebb18bfcb20f4301b05923a1435e9f8408f47da74196",
    ),
    "rfc6763.txt": (
        "rfc6763", 'RFC 6763 DNS-Based Service Discovery', "February 2013",
        "624208b2b36b91809475c0612a9bd168b34a4e2d4fdca8302ba99ffb43de98e7",
    ),
    "rfc6775.txt": (
        "rfc6775", 'RFC 6775 Neighbor Discovery Optimization for IPv6 over Low-Power Wireless Personal Area Networks (6LoWPANs)', "November 2012",
        "6dd3ce61b64f8bf3ef11d4ad8053186b3cf161b72b9aab2250a6b7b752f7a727",
    ),
    "rfc7250.txt": (
        "rfc7250", 'RFC 7250 Using Raw Public Keys in Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS)', "June 2014",
        "834f7695e5258237efd4638f573203b325dbe8bce66a5690f6ff730fb00538dd",
    ),
    "rfc7252.txt": (
        "rfc7252", 'RFC 7252 The Constrained Application Protocol (CoAP)', "June 2014",
        "abfe8cce3370b5b32487421b35725eb6eaf962ea454cad008b5a5cd052e27c5f",
    ),
    "rfc7301.txt": (
        "rfc7301", 'RFC 7301 Transport Layer Security (TLS) Application-Layer Protocol Negotiation Extension', "July 2014",
        "ba122aee58871c604c9e98e2c9f81d5042e4056bd497cd41e23ad80fe3123222",
    ),
    "rfc7366.txt": (
        "rfc7366", 'RFC 7366 Encrypt-then-MAC for Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS)', "September 2014",
        "5dadf33fbc770231ac309c79e71c84a68a321b1c7d2fd0b9de654ed029c91f4f",
    ),
    "rfc7390.txt": (
        "rfc7390", 'RFC 7390 Group Communication for the Constrained Application Protocol (CoAP)', "October 2014",
        "44ef629d22bc46ce1a72f9a952a7b337de7151da37a8314f66380d0e3c802fa8",
    ),
    "rfc7413.txt": (
        "rfc7413", 'RFC 7413 TCP Fast Open', "December 2014",
        "ea094553d58f53df919071b597d3dd0ac1ab512e297271a89463101f8bf6eb16",
    ),
    "rfc7627.txt": (
        "rfc7627", 'RFC 7627 Transport Layer Security (TLS) Session Hash and Extended Master Secret Extension', "September 2015",
        "3e908b1a511f5894b64b2c7867c5e0e8db43896add4d99a340fe67a07ee11a59",
    ),
    "rfc7641.txt": (
        "rfc7641", 'RFC 7641 Observing Resources in the Constrained Application Protocol (CoAP)', "September 2015",
        "5f1a4fce0f4754ab0de0f10eed23c4a7ce48fdd657bc4a88712c5b860a1d701f",
    ),
    "rfc7668.txt": (
        "rfc7668", 'RFC 7668 IPv6 over BLUETOOTH(R) Low Energy', "October 2015",
        "553f019264e5b403bf173560e1c08741497fa52337d37c32d7203101b5d01da2",
    ),
    "rfc768.txt": (
        "rfc768", 'RFC 768 User Datagram Protocol', "August 1980",
        "7dc8880e1ecef9c3f9da0db4b876a16e96bfa4f0953cc9d977d414f8f680c2f0",
    ),
    "rfc7685.txt": (
        "rfc7685", 'RFC 7685 A Transport Layer Security (TLS) ClientHello Padding Extension', "October 2015",
        "872478b60fa383c204f3de4596648d5f8eeb27a07287725fc5e5ee14d2f61c1b",
    ),
    "rfc7731.txt": (
        "rfc7731", 'RFC 7731 Multicast Protocol for Low-Power and Lossy Networks (MPL)', "February 2016",
        "6b767881bde42a0666d2d508d52620547966b01470eca82f8a2eec319c4e7ede",
    ),
    "rfc7905.txt": (
        "rfc7905", 'RFC 7905 ChaCha20-Poly1305 Cipher Suites for Transport Layer Security (TLS)', "June 2016",
        "afa1e233822c6bda1f1ced014d32e6d740454415b53130fa84630a9c5ad2fe69",
    ),
    "rfc7925.txt": (
        "rfc7925", 'RFC 7925 Transport Layer Security (TLS) / Datagram Transport Layer Security (DTLS) Profiles for the Internet of Things', "July 2016",
        "eecea1d9d8c4206a95d9fc7a2001d17b87d73bb7cfc0a98b3ce6da33c505f5e3",
    ),
    "rfc7959.txt": (
        "rfc7959", 'RFC 7959 Block-Wise Transfers in the Constrained Application Protocol (CoAP)', "August 2016",
        "0b1e50d6a5d5a3684dcf990e1b25c54d6ea953a544a5c54bfb7103dec0c37da1",
    ),
    "rfc8025.txt": (
        "rfc8025", 'RFC 8025 IPv6 over Low-Power Wireless Personal Area Network (6LoWPAN) Paging Dispatch', "November 2016",
        "d950672f7e9e1fc18e9436e618cbc1cdb9d5ada06448df4506325454b19ba9b8",
    ),
    "rfc8040.txt": (
        "rfc8040", 'RFC 8040 RESTCONF Protocol', "January 2017",
        "ab4b8cf15065cf34a6dd982dbaaf8db794fca90cdba795de452d8384a4b7e15c",
    ),
    "rfc8066.txt": (
        "rfc8066", 'RFC 8066 IPv6 over Low-Power Wireless Personal Area Network (6LoWPAN) ESC Dispatch Code Points and Guidelines', "February 2017",
        "0719f355586c94bc87b11f71341cb2a5b58331460177ded8b61855cdc26ff935",
    ),
    "rfc8085.txt": (
        "rfc8085", 'RFC 8085 UDP Usage Guidelines', "March 2017",
        "9fc8fa172098ef296040c6e3708d56ff5941fdeda3faf4071c58c68059629f3c",
    ),
    "rfc8137.txt": (
        "rfc8137", 'RFC 8137 IEEE 802.15.4 Information Element for the IETF', "May 2017",
        "7856cfe600977205dce0d34fe52ceb39621a92691db2a5e040da00aa9e8953b0",
    ),
    "rfc8138.txt": (
        "rfc8138", 'RFC 8138 IPv6 over Low-Power Wireless Personal Area Network (6LoWPAN) Routing Header', "April 2017",
        "613ee603129638c7dcf87378cfa8fd03d4545af5419ccca6a3e95360426b69a3",
    ),
    "rfc8180.txt": (
        "rfc8180", 'RFC 8180 Minimal IPv6 over the TSCH Mode of IEEE 802.15.4e (6TiSCH) Configuration', "May 2017",
        "63c60693618685bd6ce1f63ab8e4a0513c533853a26c46d74d359f37e1d8e0c6",
    ),
    "rfc8200.txt": (
        "rfc8200", 'RFC 8200 Internet Protocol, Version 6 (IPv6) Specification', "July 2017",
        "371ae3f133d562db5d6385e6def4ca9914c4f831be228ea7779fd28799c2f490",
    ),
    "rfc8201.txt": (
        "rfc8201", 'RFC 8201 Path MTU Discovery for IP version 6', "July 2017",
        "96c2ea7ac1bf5810f6b817d4ac372a35f68231d2bd0e2675740f1268eb9ac752",
    ),
    "rfc8323.txt": (
        "rfc8323", 'RFC 8323 CoAP (Constrained Application Protocol) over TCP, TLS, and WebSockets', "February 2018",
        "8580e89363131387f9fc5ba7ffe664cfb7f66c6232be9cffa3900c7e17f21ed7",
    ),
    "rfc8415.txt": (
        "rfc8415", 'RFC 8415 Dynamic Host Configuration Protocol for IPv6 (DHCPv6)', "November 2018",
        "3a3540c90ef2da48caa5cba627455025ef8cff6d1f988c6d0a83305485e4aa0a",
    ),
    "rfc8422.txt": (
        "rfc8422", 'RFC 8422 Elliptic Curve Cryptography (ECC) Cipher Suites for Transport Layer Security (TLS) Versions 1.2 and Earlier', "August 2018",
        "cac45754399e5115342cf1d773a51ac5a77ad221e9336e43ceadd8f294712350",
    ),
    "rfc8428.txt": (
        "rfc8428", 'RFC 8428 Sensor Measurement Lists (SenML)', "August 2018",
        "643195be834507be9e5a8e4c8c506b8c4523159fcdd09b822963971b34faffa9",
    ),
    "rfc8446.txt": (
        "rfc8446", 'RFC 8446 The Transport Layer Security (TLS) Protocol Version 1.3', "August 2018",
        "47871bc8820a2c3b6ea89f061055577058862cf543686b82d10131239702b3bd",
    ),
    "rfc8449.txt": (
        "rfc8449", 'RFC 8449 Record Size Limit Extension for TLS', "August 2018",
        "b67744f9a9fbca30eaa0580ea51ccd455dd1448e75a7c244559954c175e84724",
    ),
    "rfc8480.txt": (
        "rfc8480", 'RFC 8480 6TiSCH Operation Sublayer (6top) Protocol (6P)', "November 2018",
        "97d73b71063083dba6effc2c05e6b774aa6a2af7bdbdd7a901679d1ecad54168",
    ),
    "rfc8505.txt": (
        "rfc8505", 'RFC 8505 Registration Extensions for IPv6 over Low-Power Wireless Personal Area Network (6LoWPAN) Neighbor Discovery', "November 2018",
        "e880c13f36521516e2c5e9cde1cb90a10dcbe398fbd0a0a8aa64692903d936c0",
    ),
    "rfc8610.txt": (
        "rfc8610", 'RFC 8610 Concise Data Definition Language (CDDL): A Notational Convention to Express Concise Binary Object Representation (CBOR) and JSON Data Structures', "June 2019",
        "3713f2a50e23a2bea0a6147ad6c4433605a00c3d00a868bfa86a42b204997089",
    ),
    "rfc8613.txt": (
        "rfc8613", 'RFC 8613 Object Security for Constrained RESTful Environments (OSCORE)', "July 2019",
        "47fe1119e036f4cccc46c2cf8b68a5747e48c85715155f2bbde97d79a8732e78",
    ),
    "rfc8724.txt": (
        "rfc8724", 'RFC 8724 SCHC: Generic Framework for Static Context Header Compression and Fragmentation', "April 2020",
        "1ac2d9be838b3bc777b791439f0c43e5e705ad7db48e5bb757f57d4d57f8ec40",
    ),
    "rfc8824.txt": (
        "rfc8824", 'RFC 8824 Static Context Header Compression (SCHC) for the Constrained Application Protocol (CoAP)', "June 2021",
        "b8277e1e913616a4ebd48b0429f16bda49e8ac065ebcd00da08f834fba7dbbe1",
    ),
    "rfc8899.txt": (
        "rfc8899", 'RFC 8899 Packetization Layer Path MTU Discovery for Datagram Transports', "September 2020",
        "174304cb9fc263675a59666cd91d8e3564c25aac858509bbda5d099dcc05f889",
    ),
    "rfc8930.txt": (
        "rfc8930", 'RFC 8930 On Forwarding 6LoWPAN Fragments over a Multi-Hop IPv6 Network', "November 2020",
        "1264d84d57ab03952155a513199722b22c1e6c9d0cb6d777a35f22d6c0485e0c",
    ),
    "rfc8931.txt": (
        "rfc8931", 'RFC 8931 IPv6 over Low-Power Wireless Personal Area Network (6LoWPAN) Selective Fragment Recovery', "November 2020",
        "beafdfbf5ea038df6b6673fa8f40af4196f782bd428d91b34790715e51c7b919",
    ),
    "rfc8949.txt": (
        "rfc8949", 'RFC 8949 Concise Binary Object Representation (CBOR)', "December 2020",
        "f1164a5b31a39350ad46abe29b83575eb933ca6c45366989c118b6b1058a214a",
    ),
    "rfc9000.txt": (
        "rfc9000", 'RFC 9000 QUIC: A UDP-Based Multiplexed and Secure Transport', "May 2021",
        "f88aae47f8b18e102024916e975e919201d8dde689cba79b01079eaedd402e22",
    ),
    "rfc9008.txt": (
        "rfc9008", 'RFC 9008 Using RPI Option Type, Routing Header for Source Routes, and IPv6-in- IPv6 Encapsulation in the RPL Data Plane', "April 2021",
        "5280da9b6259a76474e9f0bca063c34a56f1a67a29f57c42a9c35d8394d5bbe2",
    ),
    "rfc9009.txt": (
        "rfc9009", 'RFC 9009 Efficient Route Invalidation', "April 2021",
        "488fb14ead6550fe368f7cdb36123f8af1258f96417eb57fb281047e2d86df93",
    ),
    "rfc9010.txt": (
        "rfc9010", 'RFC 9010 Routing for RPL (Routing Protocol for Low-Power and Lossy Networks) Leaves', "April 2021",
        "3d716ee1a5ffb5acdef108498b9a50ed8f0ccec53f71fc0184dffb7ac5721dad",
    ),
    "rfc9011.txt": (
        "rfc9011", 'RFC 9011 Static Context Header Compression and Fragmentation (SCHC) over LoRaWAN', "April 2021",
        "37354227af2228c8a309c32eebfcb4cf53b3b93ba8af459da37b50b7f0517ef4",
    ),
    "rfc9031.txt": (
        "rfc9031", 'RFC 9031 Constrained Join Protocol (CoJP) for 6TiSCH', "May 2021",
        "e92a9caff6d79721a7f03e099a983bdca372d38983ae83309b43a66a6ed83828",
    ),
    "rfc9032.txt": (
        "rfc9032", 'RFC 9032 Encapsulation of 6TiSCH Join and Enrollment Information Elements', "May 2021",
        "f755163978149b08c84c6769f78dbc840d3fee51219f7b0fb7e0add25bf01d1b",
    ),
    "rfc9033.txt": (
        "rfc9033", 'RFC 9033 6TiSCH Minimal Scheduling Function (MSF)', "May 2021",
        "41ca1763f84c44e0c8279d84ebdeb84d00bae275343a3eb52674718fb3c78d45",
    ),
    "rfc9035.txt": (
        "rfc9035", 'RFC 9035 A Routing Protocol for Low-Power and Lossy Networks (RPL) Destination-Oriented Directed Acyclic Graph (DODAG) Configuration Option for the 6LoWPAN Routing Header', "April 2021",
        "8428f5de2bd59087fb9bb8dfafbdb90eb44181d9fd9f618046554d54836ed671",
    ),
    "rfc9146.txt": (
        "rfc9146", 'RFC 9146 Connection Identifier for DTLS 1.2', "March 2022",
        "b6a4a2ace20ceefb4c8c6c2433b21fb39bc4d7279f52030d960f981a29aac1be",
    ),
    "rfc9147.txt": (
        "rfc9147", 'RFC 9147 The Datagram Transport Layer Security (DTLS) Protocol Version 1.3', "April 2022",
        "04e2142333923e36268eb565ec44bdda4db06390114897b819c2f022cb351ebe",
    ),
    "rfc9171.txt": (
        "rfc9171-text", 'RFC 9171 Bundle Protocol Version 7', "January 2022",
        "74e542b143793c9ce41a397fca76f68782792cd0169db9f6a37b21de8dbb9ce5",
    ),
    "rfc9174.txt": (
        "rfc9174-text", 'RFC 9174 Delay-Tolerant Networking TCP Convergence-Layer Protocol Version 4', "January 2022",
        "9e25dc65c8226291b7cc6fc5284838e7a31b29748ab006dadc542ac67ded2f09",
    ),
    "rfc9175.txt": (
        "rfc9175", 'RFC 9175 Constrained Application Protocol (CoAP): Echo, Request-Tag, and Token Processing', "February 2022",
        "103a997a5a3391f9432a84162168e63c0e7de83c08cf0159339d8e7358a4666a",
    ),
    "rfc9176.txt": (
        "rfc9176", 'RFC 9176 Constrained RESTful Environments (CoRE) Resource Directory', "April 2022",
        "645d6ca563dc278e0d2bc5f26d2de5a9ffc2ff37917f5de08ad7c3d3a7fce190",
    ),
    "rfc9293.txt": (
        "rfc9293", 'RFC 9293 Transmission Control Protocol (TCP)', "August 2022",
        "6d9ac8be4b0286f8c3d337addf442b2eb6a9b14e1366594ea7fbc273f93dc2d9",
    ),
    "rfc9325.txt": (
        "rfc9325", 'RFC 9325 Recommendations for Secure Use of Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS)', "November 2022",
        "e3475381d056bde1eed65252954cce68250168454387f6799b38660806f215bc",
    ),
    "rfc9846.txt": (
        "rfc9846", 'RFC 9846 The Transport Layer Security (TLS) Protocol Version 1.3', "July 2026",
        "b1bee06a814f92ca4677c85b97519be53869b2bf8edc79ade955fb51c0402b17",
    ),
    "rfc9853.txt": (
        "rfc9853", 'RFC 9853 Return Routability Check for DTLS 1.2 and 1.3', "March 2026",
        "88b0e4322763defc5d9219d3f1405fb6d488f1c3101c4e60d5b36ff3fa8d70d0",
    ),
    "ts_103831v020301p.pdf": (
        "etsi-ts-103831-v2.3.1", 'ETSI TS 103 831 V2.3.1', "2.3.1",
        "38d4022a2037e3410b88adb3978e7bbd2b8d31d1c3ecf2f8db5912445d757184",
    ),
    "ts_1038360401v020101p.pdf": (
        "etsi-ts-103836-4-1-v2.1.1", 'ETSI TS 103 836-4-1 V2.1.1', "2.1.1",
        "248b4b0c963270882244581115e7c63fff74eff17a165e691ab7f024ef572e64",
    ),
    "ts_1038360401v020201p.pdf": (
        "etsi-ts-103836-4-1-v2.2.1", 'ETSI TS 103 836-4-1 V2.2.1', "2.2.1",
        "df3ca98b1b6219035a96a16188f4eedd7aeab4cdf3f4ca10cfa134a880ad223f",
    ),
    "ts_1038360501v020101p.pdf": (
        "etsi-ts-103836-5-1-v2.1.1", 'ETSI TS 103 836-5-1 V2.1.1', "2.1.1",
        "3d7046e73250b2df49c06b635cfb21d111b9c3a7101d2250c3579a5f07740e37",
    ),
    "ts_103899v020101p.pdf": (
        "etsi-ts-103899-v2.1.1", 'ETSI TS 103 899 V2.1.1', "2.1.1",
        "995ab018817d31991abc7b3cbcf45ad6a1c260235ba66a6a5f28d9416eb74f68",
    ),
    "ts_103900v020301p.pdf": (
        "etsi-ts-103900-v2.3.1", 'ETSI TS 103 900 V2.3.1', "2.3.1",
        "ff99eb39964bdf75668b8175352b7d5a530713685198f57b125d185fe6a2fa87",
    ),
    "ts_123287v160500p.pdf": (
        "etsi-ts-123287-v16.5.0", 'ETSI TS 123 287 V16.5.0', "16.5.0",
        "81b1ce2f0656818fb1e41bab3d1c8a733c4e45d06de4e022b17a379961e659e0",
    ),
    "ts_124587v160500p.pdf": (
        "etsi-ts-124587-v16.5.0", 'ETSI TS 124 587 V16.5.0', "16.5.0",
        "b0d116429c54f081c5245ecf66937f7f8116c981710c1142db059e37c7cca6ea",
    ),
    "ts_138211v160900p.pdf": (
        "etsi-ts-138211-v16.9.0", 'ETSI TS 138 211 V16.9.0', "16.9.0",
        "8a10b0c813ba64d3a4b8119811fb9f1b43cc72283b5477dd06d33958a44fbea6",
    ),
    "ts_138212v161400p.pdf": (
        "etsi-ts-138212-v16.14.0", 'ETSI TS 138 212 V16.14.0', "16.14.0",
        "b046b8da69fc0d649f09e2b999f1528c20cf7f9cb90594f7836982049894cfd7",
    ),
    "ts_138300v162100p.pdf": (
        "etsi-ts-138300-v16.21.0", 'ETSI TS 138 300 V16.21.0', "16.21.0",
        "f50047b4041621990161945e199824933029b69f1124fc46283d3e829b993c8f",
    ),
    "ts_138331v162100p.pdf": (
        "etsi-ts-138331-v16.21.0", 'ETSI TS 138 331 V16.21.0', "16.21.0",
        "574f97a89db7ddc15ff8fffcb761181474b4d895b28b9cd5e85bf70676b894ee",
    ),
    "wireshark-packet-socketcan.c": (
        "wireshark-packet-socketcan", 'wireshark-packet-socketcan', "snapshot",
        "2922501ea84fa15a64d9daf04cee57b707c26a2b6f52ae66ffa4ac3f76c53e11",
    ),
}
