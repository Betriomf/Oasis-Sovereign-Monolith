/*
 * OASIS SOVEREIGN MICROKERNEL — KERNEL CPU-TIME & SILICON CYCLE EFFICIENCY BENCHMARK
 * Measures process CPU time (CLOCK_PROCESS_CPUTIME_ID + getrusage) across 5e8 decisions.
 * GNU AGPL-3.0, Mariano Panzano Caballé
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>

#define PHI_INV_U64 11400714819323198485ULL
#define BITMASK_OS_RING3_ALLOW 0x8800U

static inline uint64_t cpu_now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <seed_u64> <n_ops>\n", argv[0]);
        return 1;
    }
    uint64_t seed = strtoull(argv[1], NULL, 10);
    uint64_t n_ops = strtoull(argv[2], NULL, 10);

    uint64_t phase = seed * PHI_INV_U64;
    uint64_t checksum = 0ULL;
    uint16_t acl_reg = BITMASK_OS_RING3_ALLOW;

    uint64_t t0 = cpu_now_ns();
    for (uint64_t i = 0; i < n_ops; ++i) {
        phase += PHI_INV_U64;
        uint64_t gate = ((acl_reg & BITMASK_OS_RING3_ALLOW) == BITMASK_OS_RING3_ALLOW) ? 1ULL : 0ULL;
        uint64_t rot = (phase << 13) | (phase >> (64 - 13));
        checksum ^= (rot + gate);
    }
    uint64_t t1 = cpu_now_ns();

    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    double rusage_user_ms = (double)ru.ru_utime.tv_sec * 1000.0 + (double)ru.ru_utime.tv_usec / 1000.0;

    double cpu_ns = (double)(t1 - t0);
    double cpu_ns_per_op = cpu_ns / (double)n_ops;
    printf("{\"seed\":%llu,\"n_ops\":%llu,\"cpu_ns\":%.2f,\"cpu_ns_per_op\":%.4f,\"rusage_user_ms\":%.3f,\"checksum\":\"%016llx\"}\n",
           (unsigned long long)seed,
           (unsigned long long)n_ops,
           cpu_ns,
           cpu_ns_per_op,
           rusage_user_ms,
           (unsigned long long)checksum);
    return 0;
}
