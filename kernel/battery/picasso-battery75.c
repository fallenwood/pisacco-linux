// SPDX-License-Identifier: GPL-2.0-only
/*
 * Picasso battery facade and fixed maximum-75% charger policy.
 * Requires a calibrated gauge and an independently validated AUTONOMOUS
 * charge-limit backend covering every charging path. NOT a QG/SMB5 port.
 * No register access, synthetic SOC, voltage-based SOC, charger-enable,
 * input-suspend, float-voltage, current-limit or thermal-policy writes.
 */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/power_supply.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/utsname.h>

#include "battery75-policy.h"

struct battery75 {
	struct power_supply *gauge;
	struct power_supply *charger;
	bool invert_current;
};

static int battery75_read_limit(void *context, int *percent)
{
	struct battery75 *battery = context;
	union power_supply_propval value;
	int ret;

	ret = power_supply_get_property(battery->charger,
			POWER_SUPPLY_PROP_CHARGE_CONTROL_END_THRESHOLD, &value);
	if (!ret)
		*percent = value.intval;
	return ret;
}

static int battery75_write_limit(void *context, int percent)
{
	struct battery75 *battery = context;
	union power_supply_propval value = { .intval = percent };

	return power_supply_set_property(battery->charger,
			POWER_SUPPLY_PROP_CHARGE_CONTROL_END_THRESHOLD, &value);
}

static const struct battery75_limit_ops limit_ops = {
	.read = battery75_read_limit,
	.write = battery75_write_limit,
};

static int battery75_current(struct battery75 *battery,
			     union power_supply_propval *value)
{
	int ret = power_supply_get_property(battery->gauge,
				POWER_SUPPLY_PROP_CURRENT_NOW, value);

	if (ret)
		return ret;
	if (!battery75_current_valid(value->intval))
		return -ERANGE;
	if (battery->invert_current)
		value->intval = -value->intval;
	return 0;
}

static int battery75_voltage(struct battery75 *battery,
			     union power_supply_propval *value)
{
	int ret = power_supply_get_property(battery->gauge,
				POWER_SUPPLY_PROP_VOLTAGE_NOW, value);

	if (ret)
		return ret;
	return battery75_voltage_valid(value->intval) ? 0 : -ERANGE;
}

static int battery75_get_property(struct power_supply *psy,
				 enum power_supply_property property,
				 union power_supply_propval *value)
{
	struct battery75 *battery = power_supply_get_drvdata(psy);
	union power_supply_propval voltage, amps;
	int ret;

	switch (property) {
	case POWER_SUPPLY_PROP_CHARGE_CONTROL_END_THRESHOLD:
		ret = battery75_read_limit(battery, &value->intval);
		if (ret)
			return ret;
		/* Do not advertise a cached75 if the backend lost its limit. */
		return value->intval >= 1 && value->intval <= BATTERY75_MAX_PERCENT
			? 0 : -EUCLEAN;
	case POWER_SUPPLY_PROP_STATUS:
		return power_supply_get_property(battery->charger, property, value);
	case POWER_SUPPLY_PROP_CURRENT_NOW:
		return battery75_current(battery, value);
	case POWER_SUPPLY_PROP_VOLTAGE_NOW:
		return battery75_voltage(battery, value);
	case POWER_SUPPLY_PROP_POWER_NOW:
		ret = battery75_voltage(battery, &voltage);
		if (ret)
			return ret;
		ret = battery75_current(battery, &amps);
		if (ret)
			return ret;
		/* Net battery power, NOT USB-input/adapter power or charger rating. */
		value->intval = battery75_power_uw(voltage.intval, amps.intval);
		return 0;
	default:
		ret = power_supply_get_property(battery->gauge, property, value);
		if (ret == -EINVAL || ret == -EOPNOTSUPP)
			return -ENODATA;
		if (!ret && property == POWER_SUPPLY_PROP_CAPACITY &&
		    !battery75_capacity_valid(value->intval))
			return -ERANGE;
		return ret;
	}
}

static enum power_supply_property battery75_properties[] = {
	POWER_SUPPLY_PROP_STATUS,
	POWER_SUPPLY_PROP_HEALTH,
	POWER_SUPPLY_PROP_PRESENT,
	POWER_SUPPLY_PROP_TECHNOLOGY,
	POWER_SUPPLY_PROP_CAPACITY,
	POWER_SUPPLY_PROP_VOLTAGE_NOW,
	POWER_SUPPLY_PROP_CURRENT_NOW,
	POWER_SUPPLY_PROP_POWER_NOW,
	POWER_SUPPLY_PROP_TEMP,
	POWER_SUPPLY_PROP_CHARGE_NOW,
	POWER_SUPPLY_PROP_CHARGE_FULL,
	POWER_SUPPLY_PROP_CHARGE_FULL_DESIGN,
	POWER_SUPPLY_PROP_CYCLE_COUNT,
	POWER_SUPPLY_PROP_TIME_TO_EMPTY_AVG,
	POWER_SUPPLY_PROP_TIME_TO_FULL_AVG,
	POWER_SUPPLY_PROP_CHARGE_CONTROL_END_THRESHOLD,
};

static void battery75_external_power_changed(struct power_supply *psy)
{
	power_supply_changed(psy);
}

static const struct power_supply_desc battery75_desc = {
	.name = "picasso-battery",
	.type = POWER_SUPPLY_TYPE_BATTERY,
	.properties = battery75_properties,
	.num_properties = ARRAY_SIZE(battery75_properties),
	.get_property = battery75_get_property,
	.external_power_changed = battery75_external_power_changed,
	/* No userspace write interface and no higher-limit override. */
};

static int battery75_link(struct device *consumer, struct power_supply *supplier)
{
	struct device *parent = supplier->dev.parent;

	if (!parent || parent == consumer)
		return -EINVAL;
	if (!device_is_bound(parent))
		return -EPROBE_DEFER;
	return device_link_add(consumer, parent, DL_FLAG_AUTOREMOVE_CONSUMER)
		? 0 : -ENOMEM;
}

static int battery75_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct power_supply_config config = { .fwnode = dev_fwnode(dev) };
	struct battery75 *battery;
	struct power_supply *psy;
	union power_supply_propval value;
	const char *polarity;
	int ret;

	if (!of_machine_is_compatible("xiaomi,picasso") ||
	    strcmp(utsname()->release, "7.3.1-picasso-wifi2"))
		return -ENODEV;
	/* Declarations are deployment prerequisites, not hardware proof. */
	if (!of_property_read_bool(dev->of_node, "xiaomi,calibrated-gauge") ||
	    !of_property_read_bool(dev->of_node, "xiaomi,autonomous-charge-limit"))
		return -EINVAL;
	ret = of_property_read_string(dev->of_node, "xiaomi,current-polarity", &polarity);
	if (ret || (strcmp(polarity, "charging-positive") &&
		    strcmp(polarity, "discharging-positive")))
		return -EINVAL;
	battery = devm_kzalloc(dev, sizeof(*battery), GFP_KERNEL);
	if (!battery)
		return -ENOMEM;
	battery->invert_current = !strcmp(polarity, "discharging-positive");
	battery->gauge = devm_power_supply_get_by_reference(dev, "gauge-supply");
	if (IS_ERR(battery->gauge))
		return dev_err_probe(dev, PTR_ERR(battery->gauge), "Gauge unavailable\n");
	if (!battery->gauge)
		return -EPROBE_DEFER;
	battery->charger = devm_power_supply_get_by_reference(dev, "charger-supply");
	if (IS_ERR(battery->charger))
		return dev_err_probe(dev, PTR_ERR(battery->charger), "Charger unavailable\n");
	if (!battery->charger)
		return -EPROBE_DEFER;
	if (battery->gauge->desc->type != POWER_SUPPLY_TYPE_BATTERY)
		return -EINVAL;
	ret = battery75_link(dev, battery->gauge);
	if (ret)
		return ret;
	ret = battery75_link(dev, battery->charger);
	if (ret)
		return ret;
	ret = power_supply_get_property(battery->gauge, POWER_SUPPLY_PROP_PRESENT, &value);
	if (ret || value.intval != 1)
		return ret ? ret : -ENODEV;
	ret = power_supply_get_property(battery->gauge, POWER_SUPPLY_PROP_CAPACITY, &value);
	if (ret || !battery75_capacity_valid(value.intval))
		return ret ? ret : -ERANGE;
	ret = battery75_voltage(battery, &value);
	if (ret)
		return ret;
	ret = battery75_current(battery, &value);
	if (ret)
		return ret;
	ret = power_supply_get_property(battery->gauge, POWER_SUPPLY_PROP_TEMP, &value);
	if (ret || value.intval < -400 || value.intval > 850)
		return ret ? ret : -ERANGE;
	ret = battery75_apply_limit(&limit_ops, battery);
	if (ret)
		return dev_err_probe(dev, ret, "Autonomous charge limit not confirmed\n");
	config.drv_data = battery;
	psy = devm_power_supply_register(dev, &battery75_desc, &config);
	/* Even a registration failure must not restore a higher charging limit. */
	return PTR_ERR_OR_ZERO(psy);
}

static const struct of_device_id battery75_of_match[] = {
	{ .compatible = "xiaomi,picasso-battery75" },
	{ }
};
MODULE_DEVICE_TABLE(of, battery75_of_match);

static struct platform_driver battery75_driver = {
	.probe = battery75_probe,
	.driver = {
		.name = "picasso-battery75",
		.of_match_table = battery75_of_match,
	},
};
module_platform_driver(battery75_driver);

MODULE_DESCRIPTION("Picasso battery facade requiring calibrated gauge and autonomous75% charge backend");
MODULE_LICENSE("GPL");
