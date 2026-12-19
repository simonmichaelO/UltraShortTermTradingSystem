#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <cmath>
#include <cstdint>

// Minimal MQL5 portable host shim for C++17 native bridge verification.
using string = std::string;
inline int StringLen(const string &s) { return static_cast<int>(s.size()); }
inline string IntegerToString(long long v) { return std::to_string(v); }
inline string DoubleToString(double v, int digits) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*f", digits, v);
    return string(buf);
}
template <typename T>
inline int ArrayResize(std::vector<T> &arr, int sz) {
    arr.resize(sz > 0 ? sz : 0);
    return static_cast<int>(arr.size());
}

#define USTS_S2_CMD_SET_MONITOR 2
#define USTS_S2_CMD_SET_LIVE_AUTO 4
#define USTS_S2_CMD_OK 0
#define USTS_S2_CMD_ERR_REPLAY 1
#define USTS_S2_CMD_ERR_INVALID 2
#define USTS_S2_CMD_REFUSED_LIVE_LOCKED 3

#include "usts_bridge_portable.hpp"

int main() {
    UstsS2BridgeClientState bridge;
    int runtime_mode = 0; // OFF on startup (never auto-live)
    int selected_inst = 0;
    long balance_cents = 1000000;
    long equity_cents = 1004500;
    long margin_cents = 95000;
    long daily_peak_cents = 1006000;
    int open_positions = 1;
    long now_msc = 10000;

    if (!UstsS2ConfigureBridgeClient(bridge, "native-cpp-ea-01", "native-demo-hedge-01", "SIMULATED", 15000)) {
        std::cerr << "INIT_FAIL\n";
        return 1;
    }

    string line;
    while (std::getline(std::cin, line)) {
        if (line == "QUIT") break;
        if (line == "HEARTBEAT") {
            now_msc += 1000;
            string json_out;
            if (!UstsS2BuildBridgeHeartbeatJson(
                    bridge, true, runtime_mode, selected_inst,
                    balance_cents, equity_cents, margin_cents, daily_peak_cents,
                    false, 15, open_positions, now_msc, json_out)) {
                std::cout << "ERR\n" << std::flush;
                continue;
            }
            UstsS2BridgeRecordSuccess(bridge, now_msc);
            std::cout << json_out << "\n" << std::flush;
            continue;
        }
        if (line.rfind("WIRE ", 0) == 0) {
            now_msc += 500;
            // Parse "WIRE CMD|<id>|<kind>|<arg_int>"
            string wire = line.substr(5);
            std::stringstream ss(wire);
            string tag, s_id, s_kind, s_arg;
            std::getline(ss, tag, '|');
            std::getline(ss, s_id, '|');
            std::getline(ss, s_kind, '|');
            std::getline(ss, s_arg, '|');

            UstsS2BridgeCommandWire cw;
            UstsS2InitBridgeCommandWire(cw);
            if (tag == "CMD" && !s_id.empty() && !s_kind.empty()) {
                cw.valid = true;
                cw.protocol_version = 1;
                cw.command_id = std::stol(s_id);
                cw.kind = std::stoi(s_kind);
                cw.arg_int = s_arg.empty() ? 0 : std::stoi(s_arg);
            }

            int rc = UstsS2BridgeValidateCommand(bridge, cw);
            int ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED;
            if (rc == USTS_S2_CMD_OK) {
                if (cw.kind == 1) runtime_mode = 0;        // SET_OFF
                else if (cw.kind == 2) runtime_mode = 1;   // SET_MONITOR
                else if (cw.kind == 3) runtime_mode = 2;   // SET_PAPER_SIM
                else if (cw.kind == 6 && cw.arg_int >= 0 && cw.arg_int < 10) selected_inst = cw.arg_int;
                else if (cw.kind == 7) runtime_mode = 0;   // EMERGENCY_STOP (positions kept!)
                else if (cw.kind == 8) runtime_mode = 2;   // CLEAR_EMERGENCY
                else if (cw.kind == 9) runtime_mode = 3;   // SET_DEMO_CONTROLLED
            } else {
                ack_status = USTS_S2_BRIDGE_ACK_REJECTED;
            }
            string ack_json;
            UstsS2BuildBridgeAckJson(bridge, cw.command_id, ack_status, runtime_mode, rc, now_msc, ack_json);
            std::cout << ack_json << "\n" << std::flush;
            continue;
        }
        std::cout << "UNKNOWN\n" << std::flush;
    }
    return 0;
}
