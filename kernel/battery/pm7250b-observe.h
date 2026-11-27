/* SPDX-License-Identifier: GPL-2.0-only */
/* Register/nominal ADC definitions derived from the pinned MiCode QG/SMB5
 * reference (Linux Foundation2018-2019, Xiaomi2020). No register writes.
 * Portable decoder shared with host tests; not a calibrated fuel gauge.
 */
#ifndef PICASSO_PM7250B_OBSERVE_H
#define PICASSO_PM7250B_OBSERVE_H

#define PICASSO_QG_BASE 0x4800
#define PICASSO_QG_TYPE_REG 0x4804
#define PICASSO_QG_SUBTYPE_REG 0x4805
#define PICASSO_QG_STATUS1_REG 0x4808
#define PICASSO_QG_LAST_ADC_REG 0x48c0
#define PICASSO_CHGR_STATUS1_REG 0x1006
#define PICASSO_CHGR_STATUS2_REG 0x1007
#define PICASSO_CHGR_STATUS7_REG 0x100d
#define PICASSO_CHGR_ENABLE_REG 0x1042
#define PICASSO_CHGR_RECHARGE_SOC_REG 0x107d
#define PICASSO_WDOG_CFG_REG 0x1651
#define PICASSO_WDOG_BITE_CFG_REG 0x1653

struct picasso_qg_nominal {
	int voltage_uv;
	int current_vendor_ua; /* Vendor convention: positive discharging. */
};

static inline int picasso_qg_nominal_decode(unsigned int type,
		unsigned int subtype, unsigned int status,
		unsigned int voltage_raw, unsigned int current_raw,
		struct picasso_qg_nominal *out)
{
	long long current_scale, signed_raw;

	if (type != 0x0d || (subtype != 3 && subtype != 4))
		return -19; /* ENODEV: no guessed chip/gain. */
	if ((status & 0x81) != 0x81 || voltage_raw > 0xffff ||
	    current_raw > 0xffff || voltage_raw == 0x8000 ||
	    current_raw == 0x8000)
		return -61; /* ENODATA, no defaults or reset-sentinel conversion. */
	out->voltage_uv = 194637LL * voltage_raw / 1000;
	if (out->voltage_uv < 1500000 || out->voltage_uv > 5500000)
		return -34;
	signed_raw = current_raw >= 0x8000 ? (long long)current_raw - 65536 : current_raw;
	current_scale = subtype == 3 ? 152588 : 305176;
	out->current_vendor_ua = current_scale * signed_raw / 1000;
	return 0;
}

/* This is the CHGR hardware state, not SOC, battery full or calibrated health. */
static inline const char *picasso_smb5_state(unsigned int status1)
{
	static const char *const states[] = {
		"inhibited", "trickle", "precharge", "fullon", "taper",
		"terminated", "paused", "disabled"
	};
	return states[status1 & 7];
}

static inline int picasso_smb5_hard_temp_flag(unsigned int status7)
{
	return !!(status7 & 0x0f);
}

static inline int picasso_smb5_bite_disables_charging(unsigned int bite_config)
{
	return !!(bite_config & 0x80);
}

/* Same capture control flow is compiled into the module and host tests. */
struct picasso_observe_io {
	int (*read)(void *ctx, unsigned int reg, unsigned int *value);
	int (*adc)(void *ctx, unsigned char data[4]);
	unsigned long long (*clock_ns)(void *ctx);
};

struct picasso_pm7250b_capture {
	int attempted, captured, error;
	unsigned long long started_ns, finished_ns, deadline_ns;
	unsigned int type, subtype, qg_status, voltage_raw, current_raw;
	unsigned int chgr_status1, chgr_status2, chgr_status7;
	unsigned int enable, recharge, watchdog, bite;
	struct picasso_qg_nominal nominal;
};

static inline int picasso_observe_read(const struct picasso_observe_io *io,
		void *ctx, struct picasso_pm7250b_capture *c,
		unsigned int reg, unsigned int *value)
{
	int ret;

	if (io->clock_ns(ctx) >= c->deadline_ns)
		return -110;
	ret = io->read(ctx, reg, value);
	if (!ret && io->clock_ns(ctx) >= c->deadline_ns)
		return -110;
	return ret;
}

static inline int picasso_observe_adc(const struct picasso_observe_io *io,
		void *ctx, struct picasso_pm7250b_capture *c, unsigned char data[4])
{
	int ret;

	if (io->clock_ns(ctx) >= c->deadline_ns)
		return -110;
	ret = io->adc(ctx, data);
	if (!ret && io->clock_ns(ctx) >= c->deadline_ns)
		return -110;
	return ret;
}

static inline int picasso_observe_once(struct picasso_pm7250b_capture *c,
		const struct picasso_observe_io *io, void *ctx, int permission)
{
	unsigned char first[4], second[4];
	unsigned int qg_after, charger_after;
	int ret, i;

	if (!permission)
		return -1;
	if (c->attempted)
		return c->error; /* Immutable successful result or sticky failure. */
	c->attempted = 1; /* Consumed before any register read. */
	c->started_ns = io->clock_ns(ctx);
	c->deadline_ns = c->started_ns + 3000000000ULL;
#define OBS_GET(reg, field) do { \
	ret = picasso_observe_read(io, ctx, c, (reg), &(field)); \
	if (ret) goto failed; \
} while (0)
	OBS_GET(PICASSO_QG_TYPE_REG, c->type);
	OBS_GET(PICASSO_QG_SUBTYPE_REG, c->subtype);
	if (c->type != 0x0d || (c->subtype != 3 && c->subtype != 4)) {
		ret = -19;
		goto failed;
	}
	OBS_GET(PICASSO_QG_STATUS1_REG, c->qg_status);
	if ((c->qg_status & 0x81) != 0x81) {
		ret = -61;
		goto failed;
	}
	OBS_GET(PICASSO_CHGR_STATUS1_REG, c->chgr_status1);
	ret = picasso_observe_adc(io, ctx, c, first);
	if (ret) goto failed;
	ret = picasso_observe_adc(io, ctx, c, second);
	if (ret) goto failed;
	for (i = 0; i < 4; i++) {
		if (first[i] != second[i]) {
			ret = -11;
			goto failed;
		}
	}
	OBS_GET(PICASSO_QG_STATUS1_REG, qg_after);
	OBS_GET(PICASSO_CHGR_STATUS1_REG, charger_after);
	if (qg_after != c->qg_status || charger_after != c->chgr_status1) {
		ret = -11;
		goto failed;
	}
	c->voltage_raw = first[0] | first[1] << 8;
	c->current_raw = first[2] | first[3] << 8;
	ret = picasso_qg_nominal_decode(c->type, c->subtype, c->qg_status,
			c->voltage_raw, c->current_raw, &c->nominal);
	if (ret) goto failed;
	OBS_GET(PICASSO_CHGR_STATUS2_REG, c->chgr_status2);
	OBS_GET(PICASSO_CHGR_STATUS7_REG, c->chgr_status7);
	OBS_GET(PICASSO_CHGR_ENABLE_REG, c->enable);
	OBS_GET(PICASSO_CHGR_RECHARGE_SOC_REG, c->recharge);
	OBS_GET(PICASSO_WDOG_CFG_REG, c->watchdog);
	OBS_GET(PICASSO_WDOG_BITE_CFG_REG, c->bite);
#undef OBS_GET
	c->finished_ns = io->clock_ns(ctx);
	if (c->finished_ns >= c->deadline_ns) {
		ret = -110;
		goto failed;
	}
	c->captured = 1;
	return 0;
failed:
	c->error = ret;
	return ret;
}

#endif
