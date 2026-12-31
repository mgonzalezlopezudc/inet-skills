"""Extraction, publication, and query facade for the standards corpus."""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import corpus, editions
    from . import index as structural_index
    from .model import DocumentKind, StandardDocument
    from .semantics import analyze_semantics
    from .structure import StructureAnalysis, analyze_structure, select_janus_pages
except ImportError:
    import corpus
    import editions
    import index as structural_index
    from model import DocumentKind, StandardDocument
    from semantics import analyze_semantics
    from structure import StructureAnalysis, analyze_structure, select_janus_pages


DEFAULT_STANDARDS_DIR = Path("standards")
DEFAULT_OUTPUT_DIR = DEFAULT_STANDARDS_DIR / "processed"
EXTRACTOR_IMPLEMENTATION = "poppler-pdftotext"
EXTRACTOR_VERSION = "8"
ITU_EXTRACTOR_VERSION = "8+itu-r.4"
PDFTOTEXT_ARGS = ("-layout",)
LICENSE_FOOTER_RE = re.compile(
    r"^\s*Authorized licensed use limited to: .* Downloaded on .* "
    r"IEEE Xplore\. Restrictions apply\.\s*$"
)
ITU_SYMBOLS = str.maketrans({
    "\uf03c": "<", "\uf03e": ">", "\uf06d": "µ", "\uf0a3": "≤",
    "\uf0b0": "°", "\uf0b1": "±", "\uf0b3": "≥",
})
ITU_HEADING_BLOCK_RE = re.compile(
    r"^(?:A[1-8]-\d[^\n]*|[ \t]*(?:TABLE|FIGURE)\s+\d+[^\n]*)"
    r"(?:\n[ \t]+\S[^\n]*)?", re.MULTILINE,
)


@dataclass(frozen=True)
class DocumentProfile:
    document_id: str
    title: str
    revision: str
    kind: DocumentKind
    amends: tuple[str, ...] = ()
    cover_title: str | None = None
    contents_end_page: int | None = None


# Reviewed identity contracts. Supporting PDFs are deliberately not auto-ingested
# by the structural recognizers.
IEEE_80211_2024_PDF = "80211-2024.pdf"
LEGACY_IEEE_80211_2024_PDF = "80211ax-2024.pdf"
ISO_11898_1_2024_ID = "iso-11898-1-2024"
ISO_11898_1_2024_PDF = "ISO_11898-1-2024_ed.3_id.86384_Publication_PDF_(en).pdf"
RR_VOLUME_2 = "itu-radio-regulations-2024-volume-2"
APPENDIX_18_PAGES = tuple(range(332, 338))

# Each reviewed PDF has a fixed digest, bookmark count and indexed heading
# count. Front matter and out-of-scope appendices explain the difference.
OUTLINE_SOURCES = {
    "lin-2.2a": ("e5e1a4ad3615721c519582914518730e8c49a41b527e82db77e7c3f8b8a18b98", 273, 262),
    "etsi-ts-138321-v16.13.0": ("2d94b83f34e31f22b36b7d6cd9493eb0e55e145b42fd61f7044df04ccd5f5b3f", 193, 187),
    "etsi-ts-138214-v16.11.0": ("b4f25e446352c9b42fa3387cf52e305264f6fd73507ad667e9fb816dc67789fd", 152, 146),
    "etsi-ts-138213-v16.11.0": ("e48bfd748188b8a7d09d1acbf214a52f442199e693957374b1577b311a680323", 106, 100),
    "autosar-cantp-r24-11": ("7334d633b02c443aacbe0ca25e20c319e977104eeb4bf8e67ac0358cfea34a22", 117, 117),
    "autosar-dcm-r24-11": ("cf5aeee78fda6e5a25f982f04cb146ce4a75586de7ba41913d46b0cea1cc2407", 614, 614),
    "autosar-doip-r24-11": ("0ae798b593467ef8b943f64a12c6437031d577a2f24a6f629ba33be8db942c25", 129, 129),
    "autosar-e2e-r24-11": ("ec7175a60c8d57f2e523f87df04910a2ff362481fa5a5f793755cc2302dbb461", 306, 306),
    "autosar-someip-r22-11": ("5dff7b82b7de85ba06ea2154a9f66099c0bfb82b9c53541de6e7b6c38a939fdc", 56, 56),
    "autosar-someip-sd-r22-11": ("9e3df1b68f6fb449bd165d9e950cb59a6bac3603a6ed81caf0d5123b11ed4617", 39, 39),
    "autosar-someip-sd-r21-11": ("6733d5cd522a7fdf1ffdaa281c1dcc6d57a2036a159f1279dce16d6e8b060b15", 38, 38),
    "itu-r-m2092-2": ("3203b66127ef69a25ae9fbac995702fb947d67feaec30bb812381c36d448523b", 346, 344),
    "itu-r-m1371-5": ("51227da7b51e94d301ebfce8c2cd94f3b1e00763f803fa13c7e9ade86126550c", 273, 272),
    "itu-r-m1084-5": ("0b27ab61791f5099a6128db4fb6c12ba481892465dab7e53d2c54febf615b542", 15, 14),
    "itu-radio-regulations-2024-volume-2": ("764d42e06ad8a6ee01a3c0cb609539555cb158eb6e054b966e066ed37686b6ac", 64, 1),
    "rfc9171": ("7f3d6592f8ab3158121ccee4d90f9038a2e96fcc262d638958c9c7c18d2ce6f8", 73, 67),
    "rfc9174": ("b4a5f15084c66925ee772625a8d1fb73739c2a9167c8e47285b7ef68f7ebf7c1", 87, 81),
    "rfc9172": ("d91d9ee280a984a51760274001aa0721263e9f1ebcb6ccc10ae339e1f7a734b2", 61, 55),
    "rfc9173": ("3e858fe00f648ac7b1676ee563185d0cc3ed3e1b8ad792c89b26499b60c9b267", 112, 106),
    "rfc9713": ("6314a89cd70b26d303b223252482129fc175734bd561580a9dedacf454373fde", 17, 10),
    "rfc9758": ("9ea74ac37647e759341bd5d9d94202776bcac637509474494842e3b98300d312", 70, 64),
    "imo-msc-593-111": ("91b451b9db39e292eedc8323414ed051f985c678c820da03d4db95f812796b03", 2, 9),
}

# RFC Editor text, pinned by SHA-256, form-feed page count and numbered sections.
RFC_TEXT = {
    "rfc791": ("6cfb387fcecfc1b72f2f69343c5b6951b5d263d708162e2b5c66ab8f394f6265", 51, 14),
    "rfc1122": ("9f526e6bebc868324fedb90aebbcf6e5b15c53fd373ca5d5ce1c2cdcd264e04f", 116, 127),
    "rfc3561": ("b3294169ed3e0cf87c1acc1d99ac8b428eec279c563d64fb10cc1c902a60d579", 37, 40),
    "rfc3626": ("722a7b5838ac29fe71aa48fa91ae619ab1ef8c128a754a84a98d705cefe17580", 75, 112),
    "rfc8259": ("61a5378f4255c720beb2a4b4a63b29540147c140f36988bf086291989b4cd2d7", 16, 22),
}
# Release-specific ASN.1 modules. Each reviewed assignment starts on one
# line, including the module's DEFINITIONS marker. Keep both CDD releases.
ASN_MODULES = {
    "CAM-PDU-Descriptions-v2.3.1.asn": (
        "CAM-PDU-Descriptions", "2.3.1", 36,
        "4abce4126042b6f702c1f80ff1dfe9f9cc1248950c9f505d68f8b79dac418800",
    ),
    "DENM-PDU-Descriptions-v2.3.1.asn": (
        "DENM-PDU-Description", "2.3.1", 15,
        "c0fa1aef4cf89606582e6322064cebc9fcae4a8a702aa6d7ff6c7098b1af716f",
    ),
    "VAM-PDU-Descriptions-v2.4.1.asn": (
        "VAM-PDU-Descriptions", "draft-0.0.4-2.2.1", 10,
        "a49ee1e97eb34eb1509219aad91e1f224db8b327b5ddbd4763aec8a193c7deff",
    ),
    "ETSI-ITS-CDD-60799344.asn": (
        "ETSI-ITS-CDD", "60799344", 341,
        "5b256fd75281a1403d8c6293409d59096f946faefa784ff99461c98f2c7d72b6",
    ),
    "CPM-OriginatingStationContainers-v2.1.1.asn": (
        "CPM-OriginatingStationContainers", "2.1.1", 4,
        "333146879622e54a75969ee5d18c0b839ca5426f9f42c05744fc996ba921e10d",
    ),
    "CPM-PDU-Descriptions-v2.1.1.asn": (
        "CPM-PDU-Descriptions", "2.1.1", 16,
        "90c6b015bdc99917dd36bc8e7d1ede9355374f5d3a1c12e14bb4d560340fdfa2",
    ),
    "CPM-PerceivedObjectContainer-v2.1.1.asn": (
        "CPM-PerceivedObjectContainer", "2.1.1", 3,
        "71f3482ba2a43f874aaa5dce990baeb37c892f277529de83d1275f577ce2d533",
    ),
    "CPM-PerceptionRegionContainer-v2.1.1.asn": (
        "CPM-PerceptionRegionContainer", "2.1.1", 4,
        "e8fc77e0b10fe8cec191192f49d2049add8f3c1c3c4c63a364e6b64f77750910",
    ),
    "CPM-SensorInformationContainer-v2.1.1.asn": (
        "CPM-SensorInformationContainer", "2.1.1", 3,
        "662653e5854b3d4057b98be70277d12fae2d14e8ea61808a9325b947201da462",
    ),
    "DSRC-addgrp-C-v2.3.1.asn": (
        "ETSI-ITS-DSRC-AddGrpC", "2.3.1", 26,
        "a5a97244c826797fc7dab4cf506a04fd1ec6a6369c31a9315b4d6ee5a4146da5",
    ),
    "DSRC-region-v2.3.1.asn": (
        "ETSI-ITS-DSRC-REGION", "2.3.1", 28,
        "55b2592f630a0104a2d03db7faebd387c50a4345471969585faafa621b67c55a",
    ),
    "DSRC.asn": (
        "ETSI-ITS-DSRC", "2.3.1", 196,
        "c6c1de963ec43302da11aa491d8936d924e70a11f0d4732e23bcefde2e33339d",
    ),
    "ETSI-ITS-CDD-v2.1.1.asn": (
        "ETSI-ITS-CDD", "2.1.1", 305,
        "13d6893406459a7b99bc322c3bae8e63f95114bad2ffc6e258b53ab35f02c5a0",
    ),
    "ETSI-ITS-CDD-v2.4.1.asn": (
        "ETSI-ITS-CDD", "2.4.1", 366,
        "4759290c600cd2cf273849654eb49bf278564db307e480455dc8b485d5a6803b",
    ),
    "SREM-PDU-Descriptions-v2.3.1.asn": (
        "SREM-PDU-Descriptions", "2.3.1", 2,
        "8381a329ed5259679bacc1919b8de16976d057828217d04a10a3b6946aa59596",
    ),
    "SSEM-PDU-Descriptions-v2.3.1.asn": (
        "SSEM-PDU-Descriptions", "2.3.1", 2,
        "9b71acfcd8d193892da1f9bc9e3e238269366d030ac11fcaf48cfd0b9b230658",
    ),
}
ASN_PROFILES = {
    name: DocumentProfile(
        f"asn1-{module.lower()}-v{revision}", module, revision, DocumentKind.SUPPORTING_DOCUMENT,
    )
    for name, (module, revision, _, _) in ASN_MODULES.items()
}
ASN_IDS = {profile.document_id for profile in ASN_PROFILES.values()}
ARCHIVE_PROFILES = {
    name: DocumentProfile(key, title, revision,
        DocumentKind.SUPPORTING_DOCUMENT if key.startswith((
            "linux-", "wireshark-", "nxp-", "linktype-", "itu-r-", "posix-", "etsi-tr-", "nist-",
        ))
        else DocumentKind.BASE_STANDARD)
    for name, (key, title, revision, _) in editions.EDITIONS.items()
}
ARCHIVE_PROFILES["80211bd-2022.pdf"] = replace(
    ARCHIVE_PROFILES["80211bd-2022.pdf"], kind=DocumentKind.AMENDMENT, amends=("ieee80211-2020",),
)
ARCHIVE_PROFILES["8021ASdm-2024.pdf"] = replace(
    ARCHIVE_PROFILES["8021ASdm-2024.pdf"], kind=DocumentKind.AMENDMENT, amends=("ieee8021as-2020",),
)
ARCHIVE_PROFILES["8021ASdr-2024.pdf"] = replace(
    ARCHIVE_PROFILES["8021ASdr-2024.pdf"], kind=DocumentKind.AMENDMENT, amends=("ieee8021as-2020",),
)
ARCHIVE_PROFILES["8023cg-2019.pdf"] = replace(
    ARCHIVE_PROFILES["8023cg-2019.pdf"], kind=DocumentKind.AMENDMENT, amends=("ieee8023-2018",),
)
ARCHIVE_IDS = {profile.document_id for profile in ARCHIVE_PROFILES.values()}
STRUCTURE_ONLY = OUTLINE_SOURCES.keys() | RFC_TEXT.keys() | ASN_IDS | ARCHIVE_IDS
ETSI_REFERENCE_TARGETS = ("etsi-en-302571-v", "etsi-tr-103300-1-v", "etsi-ts-103300-2-v")

DOCUMENT_PROFILES = {
    **ARCHIVE_PROFILES,
    **ASN_PROFILES,
    "80211-2012.pdf": DocumentProfile(
        "ieee80211-2012", "IEEE Std 802.11-2012", "2012", DocumentKind.BASE_STANDARD,
    ),
    "80211-2020.pdf": DocumentProfile(
        "ieee80211-2020", "IEEE Std 802.11-2020", "2020", DocumentKind.BASE_STANDARD,
    ),
    "80211ax-2021.pdf": DocumentProfile(
        "ieee80211ax-2021", "IEEE Std 802.11ax-2021", "2021", DocumentKind.AMENDMENT, ("ieee80211-2020",),
    ),
    "80211ba-2021.pdf": DocumentProfile(
        "ieee80211ba-2021", "IEEE Std 802.11ba-2021", "2021", DocumentKind.AMENDMENT, ("ieee80211-2020",),
    ),
    "80211e-2005.pdf": DocumentProfile(
        "ieee80211e-2005", "IEEE Std 802.11e-2005", "2005", DocumentKind.AMENDMENT, ("ieee80211-1999",),
    ),
    "LIN_Specification_Package_2.2A.pdf": DocumentProfile(
        "lin-2.2a", "LIN Specification Package Revision 2.2A", "2.2A", DocumentKind.BASE_STANDARD,
    ),
    "ts_138321v161300p.pdf": DocumentProfile(
        "etsi-ts-138321-v16.13.0", "ETSI TS 138 321 V16.13.0", "16.13.0", DocumentKind.BASE_STANDARD,
    ),
    "ts_138214v161100p.pdf": DocumentProfile(
        "etsi-ts-138214-v16.11.0", "ETSI TS 138 214 V16.11.0", "16.11.0", DocumentKind.BASE_STANDARD,
    ),
    "ts_138213v161100p.pdf": DocumentProfile(
        "etsi-ts-138213-v16.11.0", "ETSI TS 138 213 V16.11.0", "16.11.0", DocumentKind.BASE_STANDARD,
    ),
    "rfc791.txt": DocumentProfile(
        "rfc791", "RFC 791 Internet Protocol", "September 1981", DocumentKind.BASE_STANDARD,
    ),
    "rfc1122.txt": DocumentProfile(
        "rfc1122", "RFC 1122 Requirements for Internet Hosts - Communication Layers", "October 1989", DocumentKind.BASE_STANDARD,
    ),
    "rfc3561.txt": DocumentProfile(
        "rfc3561", "RFC 3561 Ad hoc On-Demand Distance Vector (AODV) Routing", "July 2003", DocumentKind.BASE_STANDARD,
    ),
    "rfc3626.txt": DocumentProfile(
        "rfc3626", "RFC 3626 Optimized Link State Routing Protocol (OLSR)", "October 2003", DocumentKind.BASE_STANDARD,
    ),
    "rfc8259.txt": DocumentProfile(
        "rfc8259", "RFC 8259 The JavaScript Object Notation (JSON) Data Interchange Format", "December 2017", DocumentKind.BASE_STANDARD,
    ),
    "itu-r-m2092-2.pdf": DocumentProfile(
        "itu-r-m2092-2", "Recommendation ITU-R M.2092-2", "02/2026", DocumentKind.BASE_STANDARD,
    ),
    "itu-r-m1371-5.pdf": DocumentProfile(
        "itu-r-m1371-5", "Recommendation ITU-R M.1371-5", "02/2014", DocumentKind.BASE_STANDARD,
    ),
    "itu-r-m1084-5.pdf": DocumentProfile(
        "itu-r-m1084-5", "Recommendation ITU-R M.1084-5", "03/2012", DocumentKind.BASE_STANDARD,
    ),
    "itu-radio-regulations-2024-volume-2.pdf": DocumentProfile(
        "itu-radio-regulations-2024-volume-2", "ITU Radio Regulations Volume 2, Appendix 18", "2024", DocumentKind.BASE_STANDARD,
    ),
    "rfc9171.pdf": DocumentProfile(
        "rfc9171", "RFC 9171 Bundle Protocol Version 7", "January 2022", DocumentKind.BASE_STANDARD,
    ),
    "rfc9174.pdf": DocumentProfile(
        "rfc9174", "RFC 9174 TCP Convergence-Layer Protocol Version 4", "January 2022", DocumentKind.BASE_STANDARD,
    ),
    "rfc9172.pdf": DocumentProfile(
        "rfc9172", "RFC 9172 Bundle Protocol Security (BPSec)", "January 2022", DocumentKind.BASE_STANDARD,
    ),
    "rfc9173.pdf": DocumentProfile(
        "rfc9173", "RFC 9173 Default Security Contexts for Bundle Protocol Security (BPSec)", "January 2022", DocumentKind.BASE_STANDARD,
    ),
    "rfc9713.pdf": DocumentProfile(
        "rfc9713", "RFC 9713 Bundle Protocol Version 7 Administrative Record Types Registry", "January 2025", DocumentKind.BASE_STANDARD,
    ),
    "rfc9758.pdf": DocumentProfile(
        "rfc9758", "RFC 9758 Updates to the 'ipn' URI Scheme", "May 2025", DocumentKind.BASE_STANDARD,
    ),
    "imo-msc-593-111.pdf": DocumentProfile(
        "imo-msc-593-111", "IMO MSC.593(111) Performance Standards for Shipborne VHF Data Exchange System (VDES)", "21 May 2026", DocumentKind.BASE_STANDARD,
    ),
    "ANEP-87 EDA V2 E.pdf": DocumentProfile(
        document_id="anep-87-a-v2",
        title="NATO ANEP-87 Digital Underwater Signalling Standard for Network Node Discovery & Interoperability",
        revision="Edition A Version 2",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "8021AS-2020.pdf": DocumentProfile(
        "ieee8021as-2020", "IEEE Std 802.1AS-2020", "2020", DocumentKind.BASE_STANDARD,
    ),
    "8021AS-2020_Cor1-2021.pdf": DocumentProfile(
        "ieee8021as-2020-cor1-2021", "IEEE Std 802.1AS-2020/Cor 1-2021",
        "2021", DocumentKind.CORRIGENDUM, amends=("ieee8021as-2020",),
    ),
    "8021ASdn-2024.pdf": DocumentProfile(
        "ieee8021asdn-2024", "IEEE Std 802.1ASdn-2024",
        "2024", DocumentKind.AMENDMENT, amends=("ieee8021as-2020",),
    ),
    "8021CB-2017.pdf": DocumentProfile(
        "ieee8021cb-2017", "IEEE Std 802.1CB-2017", "2017", DocumentKind.BASE_STANDARD,
    ),
    "8021CB-2017-Cor1-2026.pdf": DocumentProfile(
        "ieee8021cb-2017-cor1-2026", "IEEE Std 802.1CB-2017/Cor 1-2026",
        "2026", DocumentKind.CORRIGENDUM, amends=("ieee8021cb-2017",),
    ),
    "8021CBdb-2021.pdf": DocumentProfile(
        "ieee8021cbdb-2021", "IEEE Std 802.1CBdb-2021",
        "2021", DocumentKind.AMENDMENT, amends=("ieee8021cb-2017",),
    ),
    "8021DC-2024.pdf": DocumentProfile(
        "ieee8021dc-2024", "IEEE Std 802.1DC-2024", "2024", DocumentKind.BASE_STANDARD,
    ),
    "8021Q-2022.pdf": DocumentProfile(
        "ieee8021q-2022", "IEEE Std 802.1Q-2022", "2022", DocumentKind.BASE_STANDARD,
    ),
    "8021DG-2025.pdf": DocumentProfile(
        document_id="ieee8021dg-2025",
        title="IEEE Std 802.1DG-2025",
        revision="2025",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "80211-2016.pdf": DocumentProfile(
        document_id="ieee80211-2016",
        title="IEEE Std 802.11-2016",
        revision="2016",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "802154-2024.pdf": DocumentProfile(
        document_id="ieee802154-2024",
        title="IEEE Std 802.15.4-2024",
        revision="2024",
        kind=DocumentKind.BASE_STANDARD,
    ),
    IEEE_80211_2024_PDF: DocumentProfile(
        document_id="ieee80211-2024",
        title="IEEE Std 802.11-2024",
        revision="2024",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "80211be-2024.pdf": DocumentProfile(
        document_id="ieee80211be-2024",
        title="IEEE Std 802.11be-2024",
        revision="2024",
        kind=DocumentKind.AMENDMENT,
        amends=("ieee80211-2024",),
    ),
    "AUTOSAR_CP_SWS_CANTransportLayer-R24-11.pdf": DocumentProfile(
        "autosar-cantp-r24-11", "AUTOSAR CP Specification of CAN Transport Layer", "R24-11", DocumentKind.BASE_STANDARD,
    ),
    "AUTOSAR_CP_SWS_DiagnosticCommunicationManager-R24-11.pdf": DocumentProfile(
        "autosar-dcm-r24-11", "AUTOSAR CP Specification of Diagnostic Communication Manager",
        "R24-11", DocumentKind.BASE_STANDARD,
    ),
    "AUTOSAR_CP_SWS_DiagnosticOverIP-R24-11.pdf": DocumentProfile(
        "autosar-doip-r24-11", "AUTOSAR CP Specification of Diagnostic over IP", "R24-11", DocumentKind.BASE_STANDARD,
    ),
    "AUTOSAR_FO_PRS_E2EProtocol-R24-11.pdf": DocumentProfile(
        "autosar-e2e-r24-11", "AUTOSAR FO E2E Protocol Specification", "R24-11", DocumentKind.BASE_STANDARD,
    ),
    "AUTOSAR_PRS_SOMEIPProtocol.pdf": DocumentProfile(
        "autosar-someip-r22-11", "AUTOSAR FO SOME/IP Protocol Specification", "R22-11", DocumentKind.BASE_STANDARD,
    ),
    "AUTOSAR_PRS_SOMEIPServiceDiscoveryProtocol-R22-11.pdf": DocumentProfile(
        "autosar-someip-sd-r22-11", "AUTOSAR FO SOME/IP Service Discovery Protocol Specification",
        "R22-11", DocumentKind.BASE_STANDARD,
    ),
    "AUTOSAR_PRS_SOMEIPServiceDiscoveryProtocol.pdf": DocumentProfile(
        "autosar-someip-sd-r21-11", "AUTOSAR FO SOME/IP Service Discovery Protocol Specification",
        "R21-11", DocumentKind.BASE_STANDARD,
    ),
    "ts_10289402v020101p.pdf": DocumentProfile(
        "etsi-ts-102894-2-v2.1.1", "ETSI TS 102 894-2 V2.1.1", "2.1.1", DocumentKind.BASE_STANDARD,
    ),
    "ts_10289402v020401p.pdf": DocumentProfile(
        "etsi-ts-102894-2-v2.4.1", "ETSI TS 102 894-2 V2.4.1", "2.4.1", DocumentKind.BASE_STANDARD,
    ),
    "ts_103248v020501p.pdf": DocumentProfile(
        "etsi-ts-103248-v2.5.1", "ETSI TS 103 248 V2.5.1", "2.5.1", DocumentKind.BASE_STANDARD,
    ),
    "ts_103301v020301p.pdf": DocumentProfile(
        "etsi-ts-103301-v2.3.1", "ETSI TS 103 301 V2.3.1", "2.3.1", DocumentKind.BASE_STANDARD,
    ),
    "ts_103324v020101p.pdf": DocumentProfile(
        "etsi-ts-103324-v2.1.1", "ETSI TS 103 324 V2.1.1", "2.1.1", DocumentKind.BASE_STANDARD,
    ),
    "en_303797v020101p.pdf": DocumentProfile(
        document_id="etsi-en-303797-v2.1.1",
        title="ETSI EN 303 797 V2.1.1",
        revision="2.1.1",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "ts_10330003v020401p.pdf": DocumentProfile(
        document_id="etsi-ts-103300-3-v2.4.1",
        title="ETSI TS 103 300-3 V2.4.1",
        revision="2.4.1",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "ts_1038360402v020101p.pdf": DocumentProfile(
        document_id="etsi-ts-103836-4-2-v2.1.1",
        title="ETSI TS 103 836-4-2 V2.1.1",
        revision="2.1.1",
        kind=DocumentKind.BASE_STANDARD,
    ),
    "flexray-protocol-3.0.1.pdf": DocumentProfile(
        document_id="flexray-protocol-3.0.1",
        title="FlexRay Communications System Protocol Specification",
        revision="3.0.1",
        kind=DocumentKind.BASE_STANDARD,
        cover_title="Protocol Specification",
        contents_end_page=11,
    ),
    "flexray-epl-3.0.1.pdf": DocumentProfile(
        document_id="flexray-epl-3.0.1",
        title="FlexRay Communications System Electrical Physical Layer Specification",
        revision="3.0.1",
        kind=DocumentKind.BASE_STANDARD,
        cover_title="Electrical Physical Layer Specification",
        contents_end_page=8,
    ),
    "flexray-protocol-conformance-3.0.1.pdf": DocumentProfile(
        document_id="flexray-protocol-conformance-3.0.1",
        title="FlexRay Communications System Protocol Conformance Test Specification",
        revision="3.0.1",
        kind=DocumentKind.SUPPORTING_DOCUMENT,
        cover_title="Protocol Conformance Test Specification",
        contents_end_page=12,
    ),
    "itu-r-m1371-6.pdf": DocumentProfile(
        document_id="itu-r-m1371-6",
        title="Recommendation ITU-R M.1371-6",
        revision="6",
        kind=DocumentKind.BASE_STANDARD,
    ),
    ISO_11898_1_2024_PDF: DocumentProfile(
        document_id=ISO_11898_1_2024_ID,
        title="ISO 11898-1:2024",
        revision="2024",
        kind=DocumentKind.BASE_STANDARD,
        contents_end_page=5,
    ),
}


def discover_pdfs(standards_dir: Path) -> list[Path]:
    root = Path(standards_dir)
    if (root / "source").is_dir():
        root = root / "source"
    if root.name == "source":
        return [path for org in sorted(root.iterdir()) if org.is_dir()
                for path in discover_pdfs(org)]
    paths = []
    for name in DOCUMENT_PROFILES:
        path = root / name
        if name == IEEE_80211_2024_PDF and not path.is_file():
            path = root / LEGACY_IEEE_80211_2024_PDF
        if path.is_file():
            paths.append(path)
    return paths


def profile_for_pdf(path: Path) -> DocumentProfile:
    name = Path(path).name
    if name == LEGACY_IEEE_80211_2024_PDF:
        name = IEEE_80211_2024_PDF
    try:
        return DOCUMENT_PROFILES[name]
    except KeyError as error:
        supported = ", ".join(DOCUMENT_PROFILES)
        raise ValueError(
            f"no reviewed document profile for {Path(path).name}; supported sources: {supported}"
        ) from error


def run_command(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )


def command_text(args: list[str]) -> str:
    completed = run_command(args)
    return (completed.stdout + completed.stderr).decode(
        "utf-8", errors="replace"
    ).strip()


def tool_version(name: str) -> str:
    try:
        return command_text([name, "-v"]).splitlines()[0]
    except Exception as error:
        return f"unavailable: {error}"


def pdfinfo(path: Path) -> dict[str, str]:
    values = {}
    for line in command_text(["pdfinfo", str(path)]).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key.strip()] = value.strip()
    return values


def parse_page_spec(page_spec: str | None) -> tuple[int, ...] | None:
    if page_spec is None:
        return None
    pages: list[int] = []
    for component in page_spec.split(","):
        component = component.strip()
        if not component:
            raise ValueError("page specification contains an empty component")
        if "-" in component:
            start_text, end_text = component.split("-", 1)
            start, end = int(start_text), int(end_text)
            if start <= 0 or end < start:
                raise ValueError(f"invalid page range: {component}")
            pages.extend(range(start, end + 1))
        else:
            page = int(component)
            if page <= 0:
                raise ValueError(f"invalid page number: {component}")
            pages.append(page)
    return tuple(sorted(set(pages)))


def contiguous_ranges(values: tuple[int, ...]) -> list[tuple[int, int]]:
    if not values:
        return []
    ranges = []
    start = previous = values[0]
    for value in values[1:]:
        if value == previous + 1:
            previous = value
            continue
        ranges.append((start, previous))
        start = previous = value
    ranges.append((start, previous))
    return ranges


def normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def is_license_footer_line(line: str) -> bool:
    stripped = line.strip()
    return bool(
        LICENSE_FOOTER_RE.match(stripped)
        or "Authorized licensed use limited to:" in stripped
        or "IEEE Xplore. Restrictions apply." in stripped
        or "Downloaded onrights reserved." in stripped
        or re.search(r"©\s+\d{4}\s+IEEE\. All", stripped)
        or re.search(r"Downloaded on .* IEEE Xplore", stripped)
        or stripped == "Copyright"
    )


def clean_page_text(text: str) -> str:
    lines = [
        line.rstrip()
        for line in normalize_text(text).splitlines()
        if not is_license_footer_line(line)
    ]
    return "\n".join(lines).strip()


def split_pages(text: str) -> list[str]:
    pages = normalize_text(text).split("\f")
    if pages and pages[-1] == "":
        pages.pop()
    return pages


def separate_reference_footnotes(
    pdf_path: Path, page_number: int, text: str, *,
    include_caption_labels: bool = False, numeric_caption_labels: bool = False,
    following_page: str = "",
) -> str:
    """Separate a raised footnote from a reference label with PDF coordinate evidence."""

    notes = {
        note
        for page in (text, following_page)
        for note in re.findall(
            r"^[ \t]*(\d{1,3})(?:[ \t]*\n[ \t]*|[ \t]+|(?=[A-Z]))(?=[A-Z])",
            "\n".join(page.splitlines()[-25:]), re.MULTILINE,
        )
    }
    if numeric_caption_labels:
        notes.update(re.findall(r"^\s*(\d{1,3})[ \t]+(?=\d)", text, re.MULTILINE))
        # Restrict textual superscript detection to clause and caption lines.
        heading_words = {
            word for line in ITU_HEADING_BLOCK_RE.findall(text)
            for word in re.findall(r"\b[^\W\d_]+\d{1,3}\b", line)
            if any(word.endswith(note) for note in notes)
        }
    else:
        heading_words = set()
    has_joined_clause = any(
        match.group(1) in notes
        for match in re.finditer(r"\b\d{1,2}(?:\.\d+)*\.(\d{1,3})\b", text)
    )
    has_joined_caption = include_caption_labels and any(
        label.endswith(note) and len(label) > len(note)
        for label in re.findall(
            r"\b(?:Figure|Table)\s+(?:[A-Z]{1,2}|\d{1,2})-(?:[ \t]*\n[ \t]*)?(\d+)\b", text,
        )
        for note in notes
    )
    has_joined_numeric_caption = numeric_caption_labels and any(
        label.endswith(note) and len(label) > len(note)
        for label in re.findall(r"\b(?:TABLE|FIGURE)[ \t]+(\d{3,})\b", text)
        for note in notes
    )
    if not (has_joined_clause or has_joined_caption or has_joined_numeric_caption or heading_words):
        return text
    completed = run_command([
        "pdftotext", "-bbox-layout", "-f", str(page_number), "-l", str(page_number),
        str(pdf_path), "-",
    ])
    words = tuple(ET.fromstring(completed.stdout).iter("{http://www.w3.org/1999/xhtml}word"))
    for position, (left, right) in enumerate(zip(words, words[1:])):
        if not left.text or right.text not in notes:
            continue
        clause = re.search(r"\b\d{1,2}(?:\.\d+)*\.$", left.text)
        caption = include_caption_labels and re.fullmatch(r"(?:[A-Z]{1,2}|\d{1,2})-\d+[A-Za-z]?", left.text)
        numeric_caption = (
            numeric_caption_labels and left.text.isdigit() and position > 0
            and words[position - 1].text in {"TABLE", "FIGURE"}
        )
        joined = left.text + right.text
        heading_note = joined in heading_words
        wrapped_prefix = None
        if include_caption_labels and position >= 2 and words[position - 2].text in {"Figure", "Table"}:
            prefix = words[position - 1].text or ""
            if re.fullmatch(r"(?:[A-Z]{1,2}|\d{1,2})-", prefix) and left.text.isdigit():
                wrapped_prefix = prefix
        if not (clause or caption or numeric_caption or wrapped_prefix or heading_note):
            continue
        left_height = float(left.attrib["yMax"]) - float(left.attrib["yMin"])
        right_height = float(right.attrib["yMax"]) - float(right.attrib["yMin"])
        if not (
            0 < right_height < 0.9 * left_height
            and float(right.attrib["yMax"]) < float(left.attrib["yMax"]) - 1
            and abs(float(right.attrib["xMin"]) - float(left.attrib["xMax"])) < 1.5
        ):
            continue
        if heading_note:
            token = re.compile(rf"(?<!\w){re.escape(joined)}(?!\w)")
            matches = [
                (block.start() + match.start(), block.start() + match.end())
                for block in ITU_HEADING_BLOCK_RE.finditer(text)
                for match in token.finditer(block[0])
            ]
            if len(matches) == 1:
                start, end = matches[0]
                text = text[:start] + f"{left.text} [{right.text}]" + text[end:]
        elif numeric_caption:
            text = re.sub(
                rf"(\b(?:TABLE|FIGURE)[ \t]+){re.escape(joined)}(?!\d)",
                lambda match: match[1] + left.text + " " + right.text,
                text,
            )
        elif wrapped_prefix:
            matches = tuple(re.finditer(
                rf"\b(?:Figure|Table)[ \t]+{re.escape(wrapped_prefix)}[ \t]*\n[ \t]*{re.escape(joined)}(?!\w)",
                text,
            ))
            if len(matches) == 1:
                footnote_start = matches[0].end() - len(right.text)
                text = text[:footnote_start] + " " + text[footnote_start:]
        elif text.count(joined) == 1:
            text = text.replace(joined, left.text + " " + right.text)
    return text


# The reviewed edition uses physical page positions for notes and Annex D.
JANUS_PAGE_COUNT = 108
# Reviewed English PDF. A cover and page count alone cannot detect a
# duplicated continuation page replacing a block of reservation intervals.
JANUS_SOURCE_SHA256 = "dc198a479157a891abe87987180ed2969647b24ed7644f2091b7790d84111549"
JANUS_HEADINGS = {
    13: "CHAPTER 1", 15: "CHAPTER 2", 29: "CHAPTER 3",
    31: "ANNEX A", 35: "ANNEX B", 39: "ANNEX C", 41: "ANNEX D", 107: "ANNEX E",
}


def _janus_page(number: int, text: str) -> str:
    text = "\n".join(
        line.rstrip() for line in text.splitlines()
        if not re.fullmatch(
            r"\s*(?:(?:ANNEX|Annex) [A-E] (?:to|TO)|ANEP-87|"
            r"(?:[IVX]+|[1-3A-E]-\d+)\s+Edition A Version 2)\s*", line,
        )
    ).strip("\n")
    # Poppler joins the five raised note numbers to the preceding cell.
    # Restrict the repair to the reviewed anchors, especially the numeric
    # index in Annex B. Preserve the marker even if Poppler inserts a space.
    anchors = {
        17: (("Version 4", 1), ("Annexes B & C", 2)),
        32: (("Macedonia", 3),),
        37: (("127", 4),),
        107: (("number", 5),),
    }
    for anchor, note in anchors.get(number, ()):
        text = re.sub(rf"\b{re.escape(anchor)}[ \t]*{note}\b", f"{anchor} [{note}]", text)
    return text


def _bridge_mib_page(text: str) -> str:
    """Recover the 802.1Q MIB introduction when Poppler emits CID numbers."""
    if not text.lstrip().startswith(",(((\x036WG"):
        return text
    # Page 725 lacks a Unicode map for its subset fonts. The printable
    # ASCII glyphs start at CID 3. Poppler drops parentheses and equals
    # signs as whitespace. These anchors were checked on the rendered page.
    mapping = {cid: chr(cid + 29) for cid in range(3, 98) if cid not in (10, 32)}
    mapping.update(str.maketrans("²³´\x8b", "—“”©"))
    lines = [line.translate(mapping) for line in text.split("\n") if not is_license_footer_line(line)]
    return ("\n".join(lines)
            .replace("MIB modules31I 32", "MIB modules [31, 32]")
            .replace("terms  e.g.,", "terms (e.g.,").replace("“MUST”  denote", "“MUST”) denote")
            .replace("DEFINITIONS ::  BEGIN", "DEFINITIONS ::= BEGIN")
            .replace("Copyright  C  IEEE  2022 .", "Copyright (C) IEEE (2022)."))


def extract_pdf_pages(
    pdf_path: Path, pages: tuple[int, ...] | None, pdf_page_count: int
) -> list[tuple[int, str]]:
    document_id = profile_for_pdf(pdf_path).document_id
    is_etsi = document_id.startswith("etsi-")
    is_flexray = document_id.startswith("flexray-")
    page_numbers = pages or tuple(range(1, pdf_page_count + 1))
    if page_numbers and page_numbers[-1] > pdf_page_count:
        raise ValueError(
            f"requested PDF page {page_numbers[-1]} exceeds {pdf_page_count} pages"
        )
    extracted: list[tuple[int, str]] = []
    for start, end in contiguous_ranges(page_numbers):
        # A FlexRay footnote can be printed after the source page. Read one
        # extra page for context when the selection ends before the PDF does.
        extraction_end = min(end + 1, pdf_page_count) if is_flexray else end
        completed = run_command(
            [
                "pdftotext",
                *PDFTOTEXT_ARGS,
                "-f",
                str(start),
                "-l",
                str(extraction_end),
                str(pdf_path),
                "-",
            ]
        )
        segment_pages = split_pages(
            completed.stdout.decode("utf-8", errors="replace")
        )
        expected_count = extraction_end - start + 1
        if len(segment_pages) != expected_count:
            raise RuntimeError(
                f"{pdf_path.name}: extracted {len(segment_pages)} pages for PDF range "
                f"{start}-{extraction_end}, expected {expected_count}"
            )
        for page_index, number in enumerate(range(start, end + 1)):
            text = segment_pages[page_index]
            if document_id == "ieee8021q-2022" and number == 725:
                text = _bridge_mib_page(text)
            if document_id in OUTLINE_SOURCES:
                if document_id.startswith("itu-"):
                    text = text.translate(ITU_SYMBOLS)
                if document_id == RR_VOLUME_2 and number == 1:
                    # The Arabic library notice on the cover loses one noon in Poppler.
                    text = text.replace("إﻟﻜﺘﺮو�ي", "إﻟﻜﺘﺮوني")
            elif document_id in {"ieee8023-2022", "ieee8023-2018", "ieee8021q-2014"}:
                # Some diagrams map glyphs to control bytes that invalidate
                # Poppler's bounding-box XML. Clause anchors use bookmarks.
                text = clean_page_text(re.sub(r"[\x00-\x08\x0b\x0e-\x1f]", " ", text))
            elif is_etsi:
                # The subset font in TS 138 211 maps italic i to BEL in both
                # headings on pp. 113–114. Preserve the subscript in plain text.
                if document_id == "etsi-ts-138211-v16.9.0" and number in (113, 114):
                    text = re.sub(r"mapping from \x07([fs]) to", r"mapping from i_\1 to", text)
                # Remove running headers and footers while preserving body alignment.
                lines = text.splitlines()
                text = "\n".join(
                    line.rstrip() for line in lines
                    if not re.fullmatch(r"\s*(?:\d+\s+ETSI (?:EN|TS) .+|ETSI)\s*", line)
                ).strip("\n")
            elif document_id.startswith("itu-r-"):
                text = "\n".join(
                    line.rstrip() for line in text.splitlines()
                    if not re.fullmatch(r"\s*(?:\d+\s+)?Rec\. ITU-R M\.1371-6(?:\s+\d+)?\s*", line)
                ).strip("\n")
                text = separate_reference_footnotes(
                    pdf_path, number, text.translate(ITU_SYMBOLS), numeric_caption_labels=True,
                )
            elif document_id == "anep-87-a-v2" and number > 1:
                text = _janus_page(number, text)
            elif document_id == ISO_11898_1_2024_ID:
                # The licensed copy adds two separate running watermarks.
                text = "\n".join(
                    line.rstrip() for line in text.split("\n")
                    if not line.lstrip().startswith((
                        "Copyrighted material licensed to ",
                        "No further reproduction or distribution permitted.|Printed / viewed by:",
                    )) and not re.fullmatch(
                        r"\s*(?:ISO 11898-1:2024\(en\)|© ISO 2024 – All rights reserved)\s*",
                        line,
                    )
                ).strip("\n")
                # The page folio follows a standalone zero-width footer marker.
                text = re.sub(r"\n[ \t]*\ufeff\s+(?:\d+|[ivxlcdm]+)$", "", text)
            elif is_flexray:
                # Preserve line layout and physical page numbering for the contents map.
                text = "\n".join(
                    line.rstrip() for line in text.splitlines()
                    if not re.fullmatch(
                        r"\s*FlexRay (?:Protocol(?: Conformance Test)?|Electrical Physical Layer)"
                        r" Specification(?:\s{2,}.*)?\s*"
                        r"|\s*Version 3\.0\.1\s+October 2010\s+Page \d+ of \d+\s*",
                        line,
                    )
                ).strip("\n")
                following_page = segment_pages[page_index + 1] if page_index + 1 < len(segment_pages) else ""
                text = separate_reference_footnotes(
                    pdf_path, number, text, include_caption_labels=True, following_page=following_page,
                )
            else:
                text = separate_reference_footnotes(pdf_path, number, clean_page_text(text))
            extracted.append((number, text))
    if document_id == "anep-87-a-v2" and pages is None:
        for number, body in extracted:
            heading = JANUS_HEADINGS.get(number)
            if heading and not " ".join(body.split()).startswith(heading + " "):
                raise ValueError(f"{pdf_path.name}: expected {heading} on PDF page {number}")
            if 13 <= number <= 107 and number not in (30, 34, 38, 106) and (
                not body.strip() or body.strip() == "INTENTIONALLY BLANK"
            ):
                raise ValueError(f"{pdf_path.name}: missing body text on PDF page {number}")
    return extracted


def rfc_text_pages(path: Path) -> list[tuple[int, str]]:
    # RFC Editor text uses form feeds, including one after the final page.
    pages = path.read_text(encoding="utf-8-sig").rstrip(" \t\n").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return list(enumerate(pages, 1))


def rfc_text_outline(document_id, pages):
    """Recognize numbered sections in the five pinned RFC Editor layouts."""
    items = []
    for page, text in pages:
        for line in text.splitlines():
            match = re.fullmatch(r"( *)(\d+(?:\.\d+)*)\.? +(\S.*)", line)
            if not match or "..." in line or ". ." in line:
                continue
            indent, label, title = match.groups()
            # RFC 1122 indents each level. RFC 791 centers its three chapters.
            if document_id == "rfc1122":
                if len(indent) != 3 * label.count("."):
                    continue
            elif document_id == "rfc791" and "." not in label:
                if label not in ("1", "2", "3") or not title.isupper():
                    continue
            elif indent:
                continue
            items.append((page, " ".join(line.split())))
    return tuple(items)


def publisher_outline(path: Path, document_id: str) -> tuple[tuple[int, str], ...]:
    # Poppler emits the entire outline even when rendering just the cover.
    xml = run_command(["pdftohtml", "-xml", "-i", "-stdout", "-f", "1", "-l", "1", str(path)])
    items = tuple(
        (int(item.attrib["page"]), " ".join((item.text or "").split()))
        for item in ET.fromstring(xml.stdout).iter("item")
    )
    if document_id in ARCHIVE_IDS:
        if not items:
            raise ValueError(f"{path.name}: missing publisher bookmarks")
        return items
    if len(items) != OUTLINE_SOURCES[document_id][1]:
        raise ValueError(f"{path.name}: incomplete PDF outline ({len(items)} bookmarks)")
    if document_id == "imo-msc-593-111":
        # Both PDF bookmarks say "Blank Page". Anchor the nine printed
        # sections of the annex instead, only on the digest-pinned edition.
        return (
            (3, "1 Scope"), (3, "2 Equipment functionalities"),
            (5, "3 Capability"), (5, "4 User interface"),
            (6, "5 Identification"), (6, "6 Information"), (6, "7 Security"),
            (6, "8 Operational readiness time"), (6, "9 Power supply"),
        )
    return items


def extraction_record(documents: Iterable[StandardDocument] = ()) -> corpus.ExtractionRecord:
    documents = tuple(documents)
    document_ids = {document.document_id for document in documents}
    archive = document_ids & ARCHIVE_IDS
    if archive and archive == document_ids and all(not d.source_path.endswith(".pdf") for d in documents):
        return corpus.ExtractionRecord("publisher-text", "1", (), (("sqlite", sqlite3.sqlite_version),))
    if document_ids and document_ids <= ASN_IDS:
        return corpus.ExtractionRecord("asn1-text", "1", (), (("sqlite", sqlite3.sqlite_version),))
    if document_ids and document_ids <= RFC_TEXT.keys():
        return corpus.ExtractionRecord("rfc-editor-text", "1", (), (("sqlite", sqlite3.sqlite_version),))
    has_itu = any(document_id.startswith("itu-r-") for document_id in document_ids)
    version = ITU_EXTRACTOR_VERSION if has_itu else EXTRACTOR_VERSION
    if {"ieee1588-2019", "ieee8021as-2020"} <= document_ids:
        version += "+automotive.1"
    if any(key.startswith("ieee") for key in document_ids):
        version += "+ieee-scope.1"
    if archive or any(d.document_id == RR_VOLUME_2 and d.extracted_pdf_pages is None for d in documents):
        version += "+archive.1"
    if any(re.match(r"ieee8021[a-z]", key) and key != "ieee8021dg-2025" for key in document_ids):
        version += "+802.1.1"
    if any(key.startswith("etsi-ts-103836-4-1-v") for key in document_ids):
        version += "+geonet.1"
    if any(key.startswith(ETSI_REFERENCE_TARGETS) for key in document_ids):
        version += "+its-targets.1"
    if any(key.startswith("flexray-") for key in document_ids):
        version += "+flexray.2"
    if "anep-87-a-v2" in document_ids:
        version += "+anep-87.4"
    if ISO_11898_1_2024_ID in document_ids:
        version += "+iso-11898-1.7"
    if editions.ISO_7498 in document_ids:
        version += "+iso7498-ocr.1"
    if document_ids.intersection(RFC_TEXT):
        version += "+rfc-text.1"
    if document_ids.intersection(ASN_IDS):
        version += "+asn1.1"
    extra_tools = ()
    if document_ids.intersection(OUTLINE_SOURCES) or any(k.startswith(editions.BOOKMARK_PREFIXES) for k in archive):
        version += "+outline.1"
        extra_tools = (("pdftohtml", tool_version("pdftohtml")),)
    return corpus.ExtractionRecord(
        implementation=EXTRACTOR_IMPLEMENTATION,
        version=version,
        arguments=PDFTOTEXT_ARGS + ("-bbox-layout",),
        tool_versions=(
            ("pdftotext", tool_version("pdftotext")),
            ("pdfinfo", tool_version("pdfinfo")),
            ("sqlite", sqlite3.sqlite_version),
            *extra_tools,
        ),
    )


def expected_document(
    pdf_path: Path, requested_pages: tuple[int, ...] | None
) -> StandardDocument:
    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"missing standards source: {path}")
    profile = profile_for_pdf(path)
    if path.name in ARCHIVE_PROFILES:
        digest = editions.EDITIONS[path.name][3]
        if corpus.sha256_file(path) != digest:
            raise ValueError(f"{path.name}: SHA-256 does not match the registered edition")
        if profile.document_id == editions.ISO_7498:
            editions.iso_7498_pages(path)
        if path.suffix != ".pdf":
            if requested_pages is not None:
                raise ValueError(f"{path.name}: text sources require the complete document")
            count = 1 if path.suffix == ".html" else len(rfc_text_pages(path))
            return StandardDocument(
                profile.document_id, profile.title, profile.revision, profile.kind,
                str(path.resolve()), digest, count,
            )
    if path.name in ASN_MODULES:
        digest = ASN_MODULES[path.name][3]
        if requested_pages is not None:
            raise ValueError(f"{path.name}: ASN.1 requires the complete module")
        if corpus.sha256_file(path) != digest:
            raise ValueError(f"{path.name}: SHA-256 does not match the reviewed ASN.1 module")
        return StandardDocument(
            document_id=profile.document_id, title=profile.title, revision=profile.revision,
            kind=profile.kind, source_path=str(path.resolve()), source_sha256=digest, pdf_page_count=1,
        )
    if profile.document_id in RFC_TEXT:
        digest, count, _ = RFC_TEXT[profile.document_id]
        if requested_pages is not None:
            raise ValueError(f"{path.name}: RFC text requires the complete document")
        if corpus.sha256_file(path) != digest or len(rfc_text_pages(path)) != count:
            raise ValueError(f"{path.name}: source differs from the reviewed RFC Editor text")
        return StandardDocument(
            document_id=profile.document_id, title=profile.title, revision=profile.revision,
            kind=profile.kind, source_path=str(path.resolve()), source_sha256=digest, pdf_page_count=count,
        )
    information = pdfinfo(path)
    if profile.document_id.startswith("ieee80211") and "Title" in information:
        title = information["Title"].replace("™", "").replace("‐", "-")
        if not title.startswith(profile.title):
            raise ValueError(f"{path.name}: PDF title does not match {profile.title}")
    if profile.document_id.startswith("etsi-") and "Subject" in information:
        # Official ETSI PDFs expose the designation and edition in the subject.
        subject = information["Subject"].replace(" - ", " ")
        if f"ETSI {subject}" != profile.title:
            raise ValueError(f"{path.name}: PDF subject {subject!r} does not match {profile.title}")
    page_count = int(information.get("Pages", "0"))
    if page_count <= 0:
        raise RuntimeError(f"pdfinfo did not report a positive page count for {path}")
    if profile.document_id == "anep-87-a-v2":
        if page_count != JANUS_PAGE_COUNT:
            raise ValueError(f"{path.name}: expected {JANUS_PAGE_COUNT} PDF pages, found {page_count}")
        cover = " ".join(extract_pdf_pages(path, (1,), page_count)[0][1].split())
        expected = (
            "NATO STANDARD ANEP-87 DIGITAL UNDERWATER SIGNALLING STANDARD "
            f"FOR NETWORK NODE DISCOVERY & INTEROPERABILITY {profile.revision} FEBRUARY 2024"
        )
        if not cover.startswith(expected):
            raise ValueError(f"{path.name}: PDF cover does not match {profile.title} {profile.revision}")
    if profile.document_id == "itu-r-m1371-6":
        cover = extract_pdf_pages(path, (1,), page_count)[0][1]
        if not re.search(r"^\s*Recommendation ITU-R M\.1371-6\s*\(02/2026\)", cover, re.MULTILINE):
            raise ValueError(f"{path.name}: PDF cover does not match {profile.title} (02/2026)")
    if profile.document_id == ISO_11898_1_2024_ID:
        cover = extract_pdf_pages(path, (2,), page_count)[0][1]
        if not re.search(r"^\s*ISO 11898-1\s*$", cover, re.MULTILINE) or not re.search(
            r"Third edition\s+.*?\b2024-05\b", cover, re.DOTALL
        ):
            raise ValueError(f"{path.name}: PDF cover does not match {profile.title} (third edition)")
    if requested_pages and requested_pages[-1] > page_count:
        raise ValueError(
            f"requested PDF page {requested_pages[-1]} exceeds {path.name}'s {page_count} pages"
        )
    if profile.cover_title:
        cover = extract_pdf_pages(path, (1,), page_count)[0][1]
        expected_cover = f"FlexRay Communications System {profile.cover_title} Version {profile.revision}"
        if " ".join(cover.split()) != expected_cover:
            raise ValueError(f"{path.name}: PDF cover does not match {profile.title} v{profile.revision}")
    source_sha256 = corpus.sha256_file(path)
    if profile.document_id in OUTLINE_SOURCES:
        if source_sha256 != OUTLINE_SOURCES[profile.document_id][0]:
            raise ValueError(f"{path.name}: SHA-256 does not match the reviewed publisher PDF")
        selection = APPENDIX_18_PAGES if profile.document_id == RR_VOLUME_2 else None
        if profile.document_id == RR_VOLUME_2 and requested_pages == tuple(range(1, page_count + 1)):
            # Keep the six-page Appendix 18 contract for existing ARDORA callers.
            selection = None
        elif requested_pages is not None and requested_pages != selection:
            raise ValueError(f"{path.name}: omit --pages to use the reviewed outline coverage")
        requested_pages = selection
    if profile.document_id == "anep-87-a-v2" and source_sha256 != JANUS_SOURCE_SHA256:
        raise ValueError(f"{path.name}: SHA-256 {source_sha256} does not match the reviewed ANEP-87 PDF")
    title = profile.title
    if profile.document_id == RR_VOLUME_2 and requested_pages is None:
        title = "ITU Radio Regulations Volume 2, Appendices"
    elif (profile.document_id not in OUTLINE_SOURCES and profile.document_id not in ARCHIVE_IDS
          and not profile.cover_title and profile.document_id != ISO_11898_1_2024_ID):
        title = information.get("Title") or title
    return StandardDocument(
        document_id=profile.document_id,
        title=title,
        revision=profile.revision,
        kind=profile.kind,
        source_path=str(path.resolve()),
        source_sha256=source_sha256,
        pdf_page_count=page_count,
        amends=profile.amends,
        extracted_pdf_pages=requested_pages,
    )


def _pdf_paths(standards_dir: Path, pdfs: list[str] | None) -> list[Path]:
    paths = [Path(pdf) for pdf in pdfs] if pdfs else discover_pdfs(standards_dir)
    if not paths:
        raise RuntimeError(f"no reviewed standards sources found in {standards_dir}")
    for path in paths:
        profile_for_pdf(path)
    document_ids = [profile_for_pdf(path).document_id for path in paths]
    if len(document_ids) != len(set(document_ids)):
        raise ValueError("the PDF selection contains duplicate document identities")
    return paths


def _write_jsonl(path: Path, records) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")


def _write_analysis(
    layout: corpus.CorpusLayout,
    analysis: StructureAnalysis,
    pages: list[tuple[int, str]],
    references,
) -> None:
    document_id = analysis.document.document_id
    layout.text(document_id).parent.mkdir(parents=True, exist_ok=True)
    layout.text(document_id).write_text(analysis.text, encoding="utf-8")
    layout.pages(document_id).mkdir(parents=True, exist_ok=True)
    for page_number, page_text in pages:
        layout.page(document_id, page_number).write_text(page_text, encoding="utf-8")
    _write_jsonl(layout.nodes(document_id), analysis.nodes)
    _write_jsonl(layout.occurrences(document_id), analysis.occurrences)
    _write_jsonl(layout.diagnostics(document_id), analysis.diagnostics)
    _write_jsonl(layout.references(document_id), references)


def _is_fresh(
    output_dir: Path,
    expected_documents: tuple[StandardDocument, ...],
    extractor: corpus.ExtractionRecord,
) -> bool:
    try:
        manifest = corpus.validate_complete_corpus(output_dir)
    except (corpus.CorpusError, ValueError, OSError):
        return False
    return manifest.documents == expected_documents and manifest.extractor == extractor


def build(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    standards_dir: Path = DEFAULT_STANDARDS_DIR,
    pdfs: list[str] | None = None,
    page_spec: str | None = None,
    force: bool = False,
) -> dict:
    target = Path(output_dir).resolve()
    if target.name == "processed" and (target.parent / "source").is_dir():
        raise ValueError("choose a single index under processed/ or a separate scratch directory")
    paths = _pdf_paths(Path(standards_dir), pdfs)
    requested_pages = parse_page_spec(page_spec)
    if requested_pages is not None and len(paths) != 1:
        raise ValueError("--pages requires exactly one selected PDF")
    documents = tuple(expected_document(path, requested_pages) for path in paths)
    extractor = extraction_record(documents)
    automotive_ieee = {"ieee1588-2019", "ieee8021as-2020"} <= {d.document_id for d in documents}
    if not force and _is_fresh(Path(output_dir), documents, extractor):
        return {
            "status": "fresh",
            "output_dir": str(output_dir),
            "documents": [document.to_dict() for document in documents],
        }

    analyses: dict[str, StructureAnalysis] = {}
    pages_by_document: dict[str, list[tuple[int, str]]] = {}
    with corpus.CorpusBuildTransaction(Path(output_dir)) as transaction:
        for path, document in zip(paths, documents):
            key = document.document_id
            if key in ARCHIVE_IDS or (key == RR_VOLUME_2 and document.extracted_pdf_pages is None):
                if path.suffix == ".html":
                    pages, labels = editions.html_text(path)
                elif key == editions.ISO_7498:
                    pages = editions.iso_7498_pages(path, document.extracted_pdf_pages)
                    labels = editions.heading_lines(key, pages)
                else:
                    pages = (extract_pdf_pages(path, document.extracted_pdf_pages, document.pdf_page_count)
                             if path.suffix == ".pdf" else rfc_text_pages(path))
                    if key == RR_VOLUME_2 or key.startswith(editions.BOOKMARK_PREFIXES):
                        labels = editions.bookmark_lines(key, pages, publisher_outline(path, key))
                    else:
                        labels = editions.heading_lines(key, pages)
                analysis = analyze_structure(document, pages, labelled_lines=labels,
                                             automotive_ieee=automotive_ieee)
                if not analysis.text.strip() or "\ufffd" in analysis.text:
                    raise ValueError(f"{path.name}: missing or undecodable text")
                analyses[key] = analysis
                pages_by_document[key] = pages
                continue
            if path.name in ASN_MODULES:
                # CDD V2.4.1 includes four isolated Latin-1 acute accents in
                # comments. Keep the original file and hash, normalize only the index.
                data = path.read_bytes()
                if path.name == "ETSI-ITS-CDD-v2.4.1.asn":
                    data = data.replace(b"\xb4", "´".encode())
                pages = [(1, normalize_text(data.decode("utf-8")).expandtabs())]
                analysis = analyze_structure(document, pages)
                if len(analysis.nodes) != ASN_MODULES[path.name][2]:
                    raise ValueError(f"{path.name}: unexpected ASN.1 node count ({len(analysis.nodes)})")
                analyses[document.document_id] = analysis
                pages_by_document[document.document_id] = pages
                continue
            if document.document_id in RFC_TEXT:
                pages = rfc_text_pages(path)
                outline = rfc_text_outline(document.document_id, pages)
                analysis = analyze_structure(document, pages, outline=outline)
                if len(analysis.nodes) != RFC_TEXT[document.document_id][2]:
                    raise ValueError(f"{path.name}: unexpected section count ({len(analysis.nodes)})")
                analyses[document.document_id] = analysis
                pages_by_document[document.document_id] = pages
                continue
            if document.document_id == "anep-87-a-v2" and requested_pages:
                # A selection can start in a table with no repeated heading.
                full_pages = extract_pdf_pages(path, None, document.pdf_page_count)
                analyses[document.document_id] = select_janus_pages(document, full_pages)
                pages_by_document[document.document_id] = [
                    page for page in full_pages if page[0] in requested_pages
                ]
                continue
            pages = extract_pdf_pages(
                path, document.extracted_pdf_pages, document.pdf_page_count
            )
            contents_end = profile_for_pdf(path).contents_end_page
            if document.document_id in OUTLINE_SOURCES:
                outline = publisher_outline(path, document.document_id)
                analysis = analyze_structure(document, pages, outline=outline)
                if len(analysis.nodes) != OUTLINE_SOURCES[document.document_id][2]:
                    raise ValueError(f"{path.name}: unexpected heading count ({len(analysis.nodes)})")
            elif contents_end is None:
                analysis = analyze_structure(document, pages,
                                             automotive_ieee=automotive_ieee)
            else:
                contents_start = 4 if document.document_id == ISO_11898_1_2024_ID else 3
                contents_numbers = tuple(range(contents_start, contents_end + 1))
                contents = [(number, text) for number, text in pages if number in contents_numbers]
                if len(contents) != len(contents_numbers):
                    # The contents guide a partial extraction without being included in it.
                    contents = extract_pdf_pages(path, contents_numbers, document.pdf_page_count)
                analysis = analyze_structure(document, pages, contents_pages=contents)
            analyses[document.document_id] = analysis
            pages_by_document[document.document_id] = pages
        # Skip prose cross-reference inference for outline and ASN.1 sources.
        enriched, references_by_document = analyze_semantics(
            {key: value for key, value in analyses.items() if key not in STRUCTURE_ONLY},
            target_only=[value for key, value in analyses.items() if key in STRUCTURE_ONLY
                         and (automotive_ieee or key.startswith(("etsi-ts-103836-4-1-v", *ETSI_REFERENCE_TARGETS)))],
            automotive_ieee=automotive_ieee,
        )
        analyses.update(enriched)
        for key in analyses.keys() & STRUCTURE_ONLY:
            references_by_document[key] = ()
        for document in documents:
            _write_analysis(
                transaction.layout,
                analyses[document.document_id],
                pages_by_document[document.document_id],
                references_by_document[document.document_id],
            )
        manifest = corpus.CorpusManifest(
            generated_at=datetime.now(timezone.utc).isoformat(),
            extractor=extractor,
            documents=documents,
        )
        structural_index.build_index(
            transaction.layout, manifest, analyses, references_by_document
        )
        manifest = replace(manifest, artifact_sha256=transaction.layout.checksums(documents))
        corpus.write_manifest(transaction.layout.root, manifest)
        published = transaction.commit()

    return {
        "status": "built",
        "output_dir": str(published.root),
        "documents": [
            {
                **document.to_dict(),
                "node_count": len(analyses[document.document_id].nodes),
                "occurrence_count": len(analyses[document.document_id].occurrences),
                "diagnostic_count": len(analyses[document.document_id].diagnostics),
                "reference_count": len(references_by_document[document.document_id]),
            }
            for document in documents
        ],
    }


def search(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    query: str | None = None,
    limit: int = 10,
    document_id: str | None = None,
    kind: str | None = None,
) -> list[dict]:
    if not query:
        raise ValueError("missing search query")
    return structural_index.search(
        Path(output_dir), query, limit=limit, document_id=document_id, kind=kind
    )


def get(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
    source_span: str | None = None,
    occurrence: int | None = None,
    include_children: bool = False,
    include_ancestors: bool = False,
    context_characters: int = 0,
) -> dict:
    if source_span is not None:
        if occurrence is not None:
            raise ValueError("--occurrence cannot select a source span")
        return structural_index.get_source_span(
            Path(output_dir), source_span, context_characters=context_characters
        )
    return structural_index.get_node(
        Path(output_dir),
        kind=kind,
        label=label,
        document_id=document_id,
        node_id=node_id,
        occurrence=occurrence,
        include_children=include_children,
        include_ancestors=include_ancestors,
        context_characters=context_characters,
    )


def lint(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    document_id: str | None = None,
    minimum_severity: str = "warning",
    limit: int = 100,
) -> dict:
    return structural_index.lint(
        Path(output_dir),
        document_id=document_id,
        minimum_severity=minimum_severity,
        limit=limit,
    )


def refs(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
    limit: int = 100,
) -> dict:
    return structural_index.references(
        Path(output_dir),
        kind=kind,
        label=label,
        document_id=document_id,
        node_id=node_id,
        limit=limit,
    )


def referenced_by(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
    limit: int = 100,
    occurrence: int | None = None,
) -> dict:
    return structural_index.referenced_by(
        Path(output_dir),
        occurrence=occurrence,
        kind=kind,
        label=label,
        document_id=document_id,
        node_id=node_id,
        limit=limit,
    )


def define(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    term: str,
    document_id: str | None = None,
    occurrence: int | None = None,
) -> dict:
    return structural_index.define(
        Path(output_dir), term, document_id=document_id, occurrence=occurrence
    )


def status(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    standards_dir: Path = DEFAULT_STANDARDS_DIR,
    pdfs: list[str] | None = None,
) -> dict:
    paths = [Path(pdf) for pdf in pdfs] if pdfs else discover_pdfs(standards_dir)
    expected = []
    source_errors = []
    for path in paths:
        try:
            expected.append(expected_document(path, None))
        except Exception as error:
            source_errors.append({"source_path": str(path), "error": str(error)})

    manifest = None
    corpus_state = "missing"
    corpus_error = None
    try:
        manifest = corpus.validate_complete_corpus(Path(output_dir))
        corpus_state = "ready"
    except corpus.IncompatibleCorpusError as error:
        corpus_state = "incompatible"
        corpus_error = str(error)
    except corpus.CorpusError as error:
        corpus_error = str(error)

    counts = {}
    if corpus_state == "ready":
        try:
            counts = structural_index.document_counts(Path(output_dir))
        except Exception as error:
            corpus_state = "incompatible"
            corpus_error = str(error)

    recorded = (
        {document.document_id: document for document in manifest.documents}
        if manifest is not None
        else {}
    )
    current_extractor = extraction_record(manifest.documents if manifest is not None else expected)
    extractor_state = "missing"
    if manifest is not None:
        extractor_state = (
            "fresh" if manifest.extractor == current_extractor else "stale"
        )
    rows = []
    for document in expected:
        saved = recorded.get(document.document_id)
        if saved and document.document_id == RR_VOLUME_2 and saved.extracted_pdf_pages is None:
            document = replace(document, extracted_pdf_pages=None, title=saved.title)
        if saved is None:
            state = "missing"
        elif saved.source_sha256 != document.source_sha256:
            state = "stale"
        elif extractor_state == "stale":
            state = "stale"
        elif document.document_id in STRUCTURE_ONLY and saved.extracted_pdf_pages != document.extracted_pdf_pages:
            state = "stale"
        elif saved.extracted_pdf_pages is not None:
            state = "partial"
        elif corpus_state != "ready":
            state = corpus_state
        else:
            state = "fresh"
        row = document.to_dict()
        if saved and saved.extracted_pdf_pages and saved.source_sha256 == document.source_sha256:
            row["extracted_pdf_pages"] = list(saved.extracted_pdf_pages)
        rows.append({**row, "state": state})

    return {
        "output_dir": str(output_dir),
        "corpus_state": corpus_state,
        "corpus_error": corpus_error,
        "format": corpus.CORPUS_FORMAT,
        "format_version": corpus.CORPUS_FORMAT_VERSION,
        "extractor_version": current_extractor.version,
        "extractor_state": extractor_state,
        "tool_versions": dict(current_extractor.tool_versions),
        "manifest": manifest.to_dict() if manifest is not None else None,
        "documents": rows,
        "corpus_documents": counts,
        "source_errors": source_errors,
    }


def check_archive(archive: Path) -> int:
    """Verify coverage independently of profile discovery, including unknown files."""
    root = archive.resolve()
    sources = {p for p in (root / "source").rglob("*") if not p.is_dir()}
    if not sources:
        raise ValueError(f"{root}: no sources")
    covered = set()
    for path in sorted((root / "processed").rglob("corpus.json")):
        index = path.parent
        organization = index.relative_to(root / "processed").parts[0]
        documents = corpus.load_manifest(index).documents
        paths = []
        for doc in documents:
            source = root / "source" / organization / Path(doc.source_path).name
            if source not in sources or str(source) != doc.source_path:
                raise ValueError(f"{index}: missing or misplaced source {doc.source_path}")
            paths.append(str(source))
        report = status(index, pdfs=paths)
        if report["source_errors"] or report["corpus_state"] != "ready" or report["extractor_state"] != "fresh":
            reason = report["source_errors"] or report["corpus_error"] or "stale extractor"
            raise ValueError(f"{index}: {reason}")
        for doc, current in zip(documents, report["documents"], strict=True):
            if (doc.document_id != current["document_id"] or doc.pdf_page_count != current["pdf_page_count"]
                    or not report["corpus_documents"][doc.document_id]["nodes"]):
                raise ValueError(f"{index}: invalid index entry for {doc.document_id}")
            if current["state"] == "fresh":
                covered.add(Path(doc.source_path))
            elif current["state"] != "partial" or doc.document_id != RR_VOLUME_2:
                raise ValueError(f"{index}: {doc.document_id} is {current['state']}")
    if missing := sources - covered:
        raise ValueError("missing full index for " + ", ".join(map(str, sorted(missing))))
    return len(covered)
