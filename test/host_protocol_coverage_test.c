
#include "sib_test.h"
#include "../helpers/sib_library.h"

#include <string.h>

/* Every Decodable protocol the firmware can report, spelled exactly as the
 * decoder's SubGhzProtocol.name. Sibyl does not link protocol code, so the
 * firmware's registry supplies these objects and a name missing from the
 * library table degrades silently to an unclassified fingerprint.
 * "RAW" and "BinRAW" are filtered out by the Decodable receiver filter and are
 * not listed. */
static const char* const firmware_names[] = {
    "Alutech AT-4N",   "Ansonic",        "BETT",           "CAME",
    "CAME Atomo",      "CAME TWEE",      "Cham_Code",      "Clemsa",
    "Dickert_MAHS",    "Doitrand",       "Dooya",          "Elplast",
    "Faac SLH",        "Feron",          "GangQi",         "GateTX",
    "Hay21",           "Hollarm",        "Holtek",         "Holtek_HT12X",
    "Honeywell Sec",   "Honeywell",      "Hormann HSM",    "Hormann BiSecur",
    "iDo 117/111",     "Intertechno_V3", "KeeLoq",         "KIA Seed",
    "KingGates Stylo4\xAEk",             "Legrand",        "Linear",
    "LinearDelta3",    "Magellan",       "Marantec",       "Marantec24",
    "Mastercode",      "MegaCode",       "Nero Radio",     "Nero Sketch",
    "Nice FLO",        "Nice FloR-S",    "Phoenix_V2",     "Power Smart",
    "Princeton",       "Revers_RB2",     "Roger",          "Scher-Khan",
    "Security+ 1.0",   "Security+ 2.0",  "SMC5326",        "Somfy Keytis",
    "Somfy Telis",     "Star Line",      "X10",
};

int main(void) {
    for(size_t i = 0; i < sizeof(firmware_names) / sizeof(firmware_names[0]); i++) {
        SibProtoInfo info;
        CHECK(sib_protocol_lookup(firmware_names[i], &info), "no row for \"%s\"",
              firmware_names[i]);
        CHECK(info.note && info.note[0], "\"%s\" has an empty note", firmware_names[i]);
    }
    return sib_report("protocol_coverage");
}
