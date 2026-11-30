package com.tien.notificationservice.controller;

import static org.mockito.Mockito.*;
import java.util.Map;
import com.tien.event.dto.NotificationEvent;
import com.tien.notificationservice.service.EmailService;
import com.tien.notificationservice.service.NotificationService;
import org.junit.jupiter.api.Test;

class NotificationControllerTest {
    @Test void savesInAppNotificationEvenWhenEmailFails() {
        var email = mock(EmailService.class);
        var notifications = mock(NotificationService.class);
        when(email.sendEmail(any())).thenThrow(new RuntimeException("Provider unavailable"));
        var controller = new NotificationController(email, notifications);
        controller.listenNotificationDelivery(NotificationEvent.builder().recipient("test@example.invalid")
                .subject("Test").body("Body").param(Map.of("userId", "user")).build());
        verify(notifications).createNotification("user", "SYSTEM", "Test", "Body", null, null, null);
    }
    @Test void supportsInAppNotificationWithoutEmailRecipient() {
        var email = mock(EmailService.class);
        var notifications = mock(NotificationService.class);
        new NotificationController(email, notifications).listenNotificationDelivery(NotificationEvent.builder()
                .subject("Test").body("Body").param(Map.of("userId", "user", "type", "SYSTEM")).build());
        verify(notifications).createNotification("user", "SYSTEM", "Test", "Body", null, null, null);
        verifyNoInteractions(email);
    }
}
