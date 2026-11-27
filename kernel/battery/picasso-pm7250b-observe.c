// SPDX-License-Identifier: GPL-2.0-only
/* Opt-in, one-attempt PM7250B QG/SMB5 diagnostic snapshot.
 * NOT a gauge/charger driver, CAPACITY source or75% enforcement.
 * No device creation, raw bus registration, hold/release, sticky-clear,
 * SOC/SDAM, PON/RTC, watchdog-pet, enable or charger register writes.
 */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/slab.h>
#include <linux/spmi.h>
#include <linux/string.h>
#include <linux/sysfs.h>
#include <linux/utsname.h>
#include <soc/qcom/qcom-spmi-pmic.h>

#include "pm7250b-observe.h"

static bool allow_reads;
module_param(allow_reads, bool, 0400);
MODULE_PARM_DESC(allow_reads, "Explicit future snapshot permission; defaultfalse. Not deployment/PON permission");

struct pm7250b_observer {
	struct device *parent;
	struct regmap *map;
	struct mutex lock;
	struct picasso_pm7250b_capture capture;
};

static int observer_bound(struct pm7250b_observer *observer)
{
	if (!device_is_bound(observer->parent) || !observer->parent->driver ||
	    strcmp(observer->parent->driver->name, "pmic-spmi"))
		return -ENODEV;
	return 0;
}

static int observer_read(void *context, unsigned int address, unsigned int *value)
{
	struct pm7250b_observer *observer = context;
	int ret = observer_bound(observer);

	return ret ? ret : regmap_read(observer->map, address, value);
}

static int observer_adc(void *context, unsigned char data[4])
{
	struct pm7250b_observer *observer = context;
	int ret = observer_bound(observer);

	return ret ? ret : regmap_bulk_read(observer->map, PICASSO_QG_LAST_ADC_REG, data, 4);
}

static unsigned long long observer_clock(void *context)
{
	return ktime_get_boottime_ns();
}

static const struct picasso_observe_io observer_io = {
	.read = observer_read, .adc = observer_adc, .clock_ns = observer_clock,
};

static ssize_t snapshot_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct pm7250b_observer *observer = dev_get_drvdata(dev);
	struct picasso_pm7250b_capture *c = &observer->capture;
	ssize_t ret;

	if (!mutex_trylock(&observer->lock))
		return -EBUSY;
	ret = picasso_observe_once(c, &observer_io, observer, allow_reads);
	if (ret)
		goto out;
	ret = sysfs_emit(buf,
		"{\"evidence\":\"pm7250b_readonly_diagnostic_v1\","
		"\"cached_capture\":true,\"capture_start_boottime_ns\":%llu,"
		"\"capture_end_boottime_ns\":%llu,\"qg_type\":%u,\"qg_subtype\":%u,"
		"\"qg_status1\":%u,\"voltage_raw\":%u,\"current_raw\":%u,"
		"\"nominal_last_adc_voltage_uv\":%d,\"nominal_vendor_current_ua\":%d,"
		"\"nominal_current_sign\":\"positive_discharging\","
		"\"measurement_age_unknown\":true,\"not_atomic_or_pack_calibrated\":true,"
		"\"capacity_percent\":null,\"battery_temperature\":null,"
		"\"reliable_charging_speed\":false,\"charge_limit75_active\":null,"
		"\"implements_charge_limit\":false,"
		"\"chgr_status1\":%u,\"chgr_status2\":%u,\"chgr_status7\":%u,"
		"\"charger_hardware_state\":\"%s\",\"hard_temp_flags\":%u,"
		"\"charging_enable_register\":%u,\"recharge_soc_register\":%u,"
		"\"recharge_register_is_not_upper_charge_ceiling\":true,"
		"\"watchdog_config\":%u,\"bite_config\":%u,"
		"\"bite_disable_charging_configured\":%u,"
		"\"watchdog_operation_verified\":false,\"register_writes\":false}\n",
		c->started_ns, c->finished_ns, c->type, c->subtype, c->qg_status,
		c->voltage_raw, c->current_raw, c->nominal.voltage_uv,
		c->nominal.current_vendor_ua, c->chgr_status1, c->chgr_status2,
		c->chgr_status7, picasso_smb5_state(c->chgr_status1),
		picasso_smb5_hard_temp_flag(c->chgr_status7), c->enable,
		c->recharge, c->watchdog, c->bite,
		picasso_smb5_bite_disables_charging(c->bite));
out:
	mutex_unlock(&observer->lock);
	return ret;
}
static DEVICE_ATTR(snapshot, 0400, snapshot_show, NULL);

static ssize_t capture_state_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct pm7250b_observer *observer = dev_get_drvdata(dev);
	struct picasso_pm7250b_capture *c = &observer->capture;
	ssize_t ret;

	if (!mutex_trylock(&observer->lock))
		return -EBUSY;
	ret = sysfs_emit(buf, "permission=%u attempted=%d captured=%d error=%d\n",
		allow_reads, c->attempted, c->captured, c->error);
	mutex_unlock(&observer->lock);
	return ret;
}
static DEVICE_ATTR(capture_state, 0400, capture_state_show, NULL);

static struct attribute *observer_attrs[] = {
	&dev_attr_snapshot.attr, &dev_attr_capture_state.attr, NULL
};
static const struct attribute_group observer_group = { .attrs = observer_attrs };

static int observer_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct pm7250b_observer *observer;
	const struct qcom_spmi_pmic *pmic;
	struct spmi_device *sdev;
	u32 base;

	if (!of_machine_is_compatible("xiaomi,picasso") ||
	    strcmp(utsname()->release, "7.3.1-picasso-wifi2"))
		return -ENODEV;
	if (!dev->parent || !dev->parent->bus || strcmp(dev->parent->bus->name, "spmi") ||
	    !of_device_is_compatible(dev->parent->of_node, "qcom,pm7250b") ||
	    !of_property_read_bool(dev->of_node, "xiaomi,diagnostic-read-only") ||
	    of_property_read_u32(dev->of_node, "reg", &base) || base != PICASSO_QG_BASE)
		return -EINVAL;
	if (!device_is_bound(dev->parent))
		return -EPROBE_DEFER;
	if (!dev->parent->driver || strcmp(dev->parent->driver->name, "pmic-spmi"))
		return -ENODEV;
	sdev = to_spmi_device(dev->parent);
	if (sdev->usid != 2)
		return -ENODEV;
	/* Existing parent's cached revision, not a new PMIC register read. */
	pmic = qcom_pmic_get(dev);
	if (IS_ERR(pmic))
		return PTR_ERR(pmic);
	if (pmic->subtype != PM7250B_SUBTYPE)
		return -ENODEV;
	observer = devm_kzalloc(dev, sizeof(*observer), GFP_KERNEL);
	if (!observer)
		return -ENOMEM;
	observer->parent = dev->parent;
	observer->map = dev_get_regmap(dev->parent, NULL);
	if (!observer->map)
		return -EPROBE_DEFER;
	mutex_init(&observer->lock);
	platform_set_drvdata(pdev, observer);
	return devm_device_add_group(dev, &observer_group);
}

static const struct of_device_id observer_of_match[] = {
	{ .compatible = "xiaomi,picasso-pm7250b-observe" }, { }
};
MODULE_DEVICE_TABLE(of, observer_of_match);
static struct platform_driver observer_driver = {
	.probe = observer_probe,
	.driver = { .name = "picasso-pm7250b-observe", .of_match_table = observer_of_match },
};
module_platform_driver(observer_driver);
MODULE_DESCRIPTION("Inert-by-default PM7250B QG/SMB5 diagnostic observer; no SOC or charging control");
MODULE_LICENSE("GPL");
