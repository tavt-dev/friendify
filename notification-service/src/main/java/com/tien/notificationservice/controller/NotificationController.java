package com.tien.notificationservice.controller;

import java.util.Map;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import com.tien.event.dto.NotificationEvent;
import com.tien.notificationservice.dto.request.Recipient;
import com.tien.notificationservice.dto.request.SendEmailRequest;
import com.tien.notificationservice.service.EmailService;
import com.tien.notificationservice.service.NotificationService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Component
@RequiredArgsConstructor
public class NotificationController {
    private final EmailService emailService;
    private final NotificationService notificationService;

    @KafkaListener(topics = "notification-delivery")
    public void listenNotificationDelivery(NotificationEvent message) {
        if (message == null) return;
        Map<String, Object> params = message.getParam();
        if (params != null && params.get("userId") != null) {
            // In-app delivery must not depend on the availability of the email provider.
            notificationService.createNotification(params.get("userId").toString(),
                    value(params, "type", "SYSTEM"),
                    message.getSubject() != null ? message.getSubject() : "Notification",
                    message.getBody() != null ? message.getBody() : "",
                    value(params, "relatedUserId", null), value(params, "relatedEntityId", null),
                    value(params, "relatedEntityType", null));
        }
        if (message.getRecipient() == null || message.getRecipient().isBlank()) return;
        try {
            emailService.sendEmail(SendEmailRequest.builder()
                    .to(Recipient.builder().email(message.getRecipient()).build())
                    .subject(message.getSubject()).htmlContent(message.getBody()).build());
        } catch (Exception exception) {
            log.error("Email delivery failed for recipient {}", message.getRecipient(), exception);
        }
    }

    private String value(Map<String, Object> params, String key, String fallback) {
        return params.get(key) != null ? params.get(key).toString() : fallback;
    }
}
