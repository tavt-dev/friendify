package com.tien.chatservice.configuration;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.List;
import java.util.Optional;
import com.tien.chatservice.exception.AppException;
import com.tien.chatservice.repository.ConversationRepository;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.stomp.*;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

class WebSocketAuthInterceptorTest {
    private final CustomJwtDecoder decoder = mock(CustomJwtDecoder.class);
    private final ConversationRepository conversations = mock(ConversationRepository.class);
    private final WebSocketAuthInterceptor interceptor = new WebSocketAuthInterceptor(decoder, conversations);
    private final UsernamePasswordAuthenticationToken user = new UsernamePasswordAuthenticationToken("user", "", List.of());
    @AfterEach void clear() { SecurityContextHolder.clearContext(); }
    private Message<byte[]> message(StompCommand command, String destination, boolean authenticated) {
        var accessor = StompHeaderAccessor.create(command);
        accessor.setDestination(destination);
        if (authenticated) accessor.setUser(user);
        accessor.setLeaveMutable(true);
        return MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
    }
    @Test void connectRequiresToken() {
        assertThrows(AppException.class, () -> interceptor.preSend(message(StompCommand.CONNECT, "", false), null));
    }
    @Test void nonMemberCannotSubscribeToPrivateConversation() {
        when(conversations.findById("private")).thenReturn(Optional.empty());
        assertThrows(AppException.class, () -> interceptor.preSend(message(StompCommand.SUBSCRIBE, "/topic/conversation/private", true), null));
    }
    @Test void cannotPublishDirectlyToBrokerTopics() {
        assertThrows(AppException.class, () -> interceptor.preSend(message(StompCommand.SEND, "/topic/conversation/private", true), null));
    }
    @Test void cannotSubscribeWithWildcards() {
        assertThrows(AppException.class, () -> interceptor.preSend(message(StompCommand.SUBSCRIBE, "/topic/**", true), null));
    }
    @Test void handlerThreadReceivesAndClearsAuthentication() {
        var message = message(StompCommand.SEND, "/app/chat.sendMessage", true);
        interceptor.beforeHandle(message, null, null);
        assertEquals("user", SecurityContextHolder.getContext().getAuthentication().getName());
        interceptor.afterMessageHandled(message, null, null, null);
        assertNull(SecurityContextHolder.getContext().getAuthentication());
    }
}
