"""Generate per-device HA automations. Supply local entity IDs at installation."""
def build(side, prefix, mobile, telegram):
    main = prefix + "_status"
    sub = prefix + "_sub_status"
    key = "magicscoop_timeout_" + side.lower()
    flag = "input_boolean." + key
    def notify(title, message):
        return [
            {"action": mobile, "continue_on_error": True,
             "data": {"title": title, "message": message, "data": {"tag": key}}},
            {"action": "telegram_bot.send_message", "continue_on_error": True,
             "data": {"entity_id": telegram, "parse_mode": "plain_text",
                      "message": title + "\n" + message}},
        ]

    def branch(fault):
        if fault:
            condition = f"is_state('{flag}', 'off') and is_state('{main}', 'resetting') and is_state('{sub}', 'timeout')"
            title = f"MagicScoop {side} 砂盆复位超时"
            body = "设备报告 resetting / timeout，尚未恢复待机，请现场检查。"
        else:
            condition = (f"is_state('{flag}', 'on') and states('{main}') in ['standby', 'ready'] "
                         f"and states('{sub}') in ['running', 'finished'] "
                         f"and as_timestamp(now()) - as_timestamp(states['{main}'].last_changed) >= 30 "
                         f"and as_timestamp(now()) - as_timestamp(states['{sub}'].last_changed) >= 30")
            title = f"MagicScoop {side} 砂盆复位超时已解除"
            body = "设备已重新报告待机，状态稳定至少 30 秒。"
        action = "turn_on" if fault else "turn_off"
        return {"conditions": "{{ " + condition + " }}",
                "sequence": [{"action": "input_boolean." + action,
                              "target": {"entity_id": flag}}, *notify(title, body)]}
    return {key: {"name": f"MagicScoop {side} reset timeout pending"}}, {
        "id": key, "alias": "MagicScoop_Timeout_" + side, "mode": "single",
        "triggers": [
            {"trigger": "state", "entity_id": [main, sub], "to": None},
            {"trigger": "homeassistant", "event": "start"},
            {"trigger": "time_pattern", "seconds": "/30"},
        ],
        "actions": [{"choose": [branch(True), branch(False)]}],
    }
