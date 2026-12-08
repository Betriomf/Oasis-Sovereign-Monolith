/*
 * OASIS SOVEREIGN KERNEL BRIDGE (C99 Shared Library for Web Terminal & Gateway)
 * Implements a 3-stage deterministic scheduler:
 *   Stage 1: Fixed-point 32.32 Token-Bucket ingress gate
 *   Stage 2: Golden-Ratio 64-bit Weyl low-discrepancy dispatch pacing (phi^-1)
 *   Stage 3: Constant-time BitMaskOS 0x8800 capability verification
 * GNU AGPL-3.0, Mariano Panzano Caballé
 */
#include <stdint.h>

#define PHI_INV_U64 11400714819323198485ULL
#define BITMASK_OS_RING3_ALLOW 0x8800U

typedef struct {
    uint64_t phase;
    uint64_t tokens_fp32;
    uint64_t max_tokens_fp32;
    uint64_t refill_per_ns_fp32;
    uint64_t last_ns;
    uint64_t admitted_count;
    uint64_t throttled_count;
    uint16_t acl_mask;
    uint16_t _pad[3]; /* Explicit 64-bit alignment: exact sizeof == 64 bytes */
} oasis_kernel_state_t;

uint64_t oasis_kernel_sizeof_state(void) {
    return (uint64_t)sizeof(oasis_kernel_state_t);
}

void oasis_kernel_init(oasis_kernel_state_t *st, uint64_t seed, uint64_t rate_per_sec, uint64_t burst_cap, uint64_t now_ns) {
    st->phase = seed * PHI_INV_U64;
    st->max_tokens_fp32 = burst_cap << 32;
    st->tokens_fp32 = st->max_tokens_fp32;
    st->refill_per_ns_fp32 = (rate_per_sec << 32) / 1000000000ULL;
    st->last_ns = now_ns;
    st->admitted_count = 0ULL;
    st->throttled_count = 0ULL;
    st->acl_mask = BITMASK_OS_RING3_ALLOW;
    st->_pad[0] = 0U;
    st->_pad[1] = 0U;
    st->_pad[2] = 0U;
}

void oasis_kernel_set_acl(oasis_kernel_state_t *st, uint16_t new_mask) {
    st->acl_mask = new_mask;
}

/* Returns delay in nanoseconds (>= 0) if admitted, or -1LL if denied by ACL or token bucket */
int64_t oasis_kernel_schedule_ns(oasis_kernel_state_t *st, uint64_t now_ns, uint64_t window_ns) {
    if ((st->acl_mask & BITMASK_OS_RING3_ALLOW) != BITMASK_OS_RING3_ALLOW) {
        st->throttled_count++;
        return -1LL;
    }

    if (now_ns > st->last_ns) {
        uint64_t dt = now_ns - st->last_ns;
        uint64_t add = dt * st->refill_per_ns_fp32;
        st->tokens_fp32 += add;
        if (st->tokens_fp32 > st->max_tokens_fp32) {
            st->tokens_fp32 = st->max_tokens_fp32;
        }
        st->last_ns = now_ns;
    }

    const uint64_t one_token = (1ULL << 32);
    if (st->tokens_fp32 < one_token) {
        st->throttled_count++;
        return -1LL;
    }

    st->tokens_fp32 -= one_token;
    st->phase += PHI_INV_U64;
    st->admitted_count++;

    uint64_t frac32 = (st->phase >> 32);
    uint64_t delay_ns = (frac32 * window_ns) >> 32;
    return (int64_t)delay_ns;
}
