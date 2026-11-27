/* SPDX-License-Identifier: GPL-2.0-only */
/* Pure policy shared by the kernel driver and host fault-injection tests. */
#ifndef PICASSO_BATTERY75_POLICY_H
#define PICASSO_BATTERY75_POLICY_H

#define BATTERY75_MAX_PERCENT 75
#define BATTERY75_INVALID (-22)
#define BATTERY75_IO_ERROR (-5)

struct battery75_limit_ops {
	int (*read)(void *context, int *percent);
	int (*write)(void *context, int percent);
};

static inline int battery75_capacity_valid(int percent)
{
	return percent >= 0 && percent <= 100;
}

/* Never raise an already stricter limit. Zero has ambiguous vendor semantics. */
static inline int battery75_limit_target(int existing)
{
	if (existing < 1 || existing > 100)
		return BATTERY75_INVALID;
	return existing < BATTERY75_MAX_PERCENT ? existing : BATTERY75_MAX_PERCENT;
}

/* One lowering write at most. No retries, no restoration to a higher limit. */
static inline int battery75_apply_limit(const struct battery75_limit_ops *ops,
				       void *context)
{
	int existing, actual, target, ret;

	ret = ops->read(context, &existing);
	if (ret)
		return ret;
	target = battery75_limit_target(existing);
	if (target < 0)
		return target;
	if (target != existing) {
		ret = ops->write(context, target);
		if (ret)
			return ret;
	}
	ret = ops->read(context, &actual);
	if (ret)
		return ret;
	if (actual < 1 || actual > target)
		return BATTERY75_IO_ERROR;
	return 0;
}

/* Single-cell sanity bounds, not electrical-safety certification. */
static inline int battery75_voltage_valid(int uv)
{
	return uv >= 1500000 && uv <= 5500000;
}

static inline int battery75_current_valid(int ua)
{
	return ua >= -10000000 && ua <= 10000000;
}

static inline long long battery75_power_uw(int voltage_uv, int current_ua)
{
	return (long long)voltage_uv * current_ua / 1000000;
}

#endif
