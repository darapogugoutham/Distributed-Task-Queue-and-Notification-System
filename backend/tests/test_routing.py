from app.queue.rabbitmq import routing_key_for


def test_routing_keys_by_task_type():
    assert routing_key_for("email.send") == "email.send"
    assert routing_key_for("webhook.send") == "webhook.send"
    assert routing_key_for("sms.send") == "sms.send"
    assert routing_key_for("report.generate") == "task.default"
