
import http from "k6/http";

export const options = {
    scenarios: {
        default: {
            executor: "constant-vus",
            vus: Number(__ENV.VUS || 10),
            duration: "60s",
            gracefulStop: "150s",
        },
    },
};

export default function () {
    http.get(
        "http://127.0.0.1:18080/compute",
        { timeout: "120s" }
    );
}
