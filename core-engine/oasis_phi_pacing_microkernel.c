/*
 * OASIS SOVEREIGN MICROKERNEL — O(1) GOLDEN-RATIO WEYL PACER + BITMASKOS 0x8800
 * C99 Pure Zero-Allocation Kernel (GNU AGPL-3.0, Mariano Panzano Caballé)
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

/* 2^64 * phi^-1 = 11400714819323198485ULL (Fibonacci / Weyl irrational step) */
#define PHI_INV_U64 11400714819323198485ULL
#define BITMASK_OS_RING3_ALLOW 0x8800U

static inline uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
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

    uint64_t t0 = now_ns();
    for (uint64_t i = 0; i < n_ops; ++i) {
        phase += PHI_INV_U64;
        /* Evaluación O(1) BitMaskOS 0x8800 + rotación áurea de 13 bits */
        uint64_t gate = ((acl_reg & BITMASK_OS_RING3_ALLOW) == BITMASK_OS_RING3_ALLOW) ? 1ULL : 0ULL;
        uint64_t rot = (phase << 13) | (phase >> (64 - 13));
        checksum ^= (rot + gate);
    }
    uint64_t t1 = now_ns();

    double elapsed_ns = (double)(t1 - t0);
    double ns_per_op = elapsed_ns / (double)n_ops;
    printf("{\"seed\":%llu,\"n_ops\":%llu,\"elapsed_ns\":%.2f,\"ns_per_op\":%.4f,\"checksum\":\"%016llx\"}\n",
           (unsigned long long)seed,
           (unsigned long long)n_ops,
           elapsed_ns,
           ns_per_op,
           (unsigned long long)checksum);
    return 0;
}
