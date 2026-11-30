package com.tien.chatservice.configuration;

import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.MessageHandler;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ExecutorChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.stereotype.Component;
import com.tien.chatservice.exception.AppException;
import com.tien.chatservice.exception.ErrorCode;
import com.tien.chatservice.repository.ConversationRepository;
import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class WebSocketAuthInterceptor implements ExecutorChannelInterceptor {
    private final CustomJwtDecoder jwtDecoder;
    private final ConversationRepository conversationRepository;

    @Override
    public Message<?> preSend(Message<?> message, MessageChannel channel) {
        var accessor = MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);
        if (accessor == null) return message;
        var command = accessor.getCommand();
        if (StompCommand.CONNECT.equals(command)) {
            String header = accessor.getFirstNativeHeader("Authorization");
            if (header == null || !header.startsWith("Bearer ")) {
                throw new AppException(ErrorCode.UNAUTHENTICATED);
            }
            try {
                var jwt = jwtDecoder.decode(header.substring(7));
                var converter = new JwtGrantedAuthoritiesConverter();
                converter.setAuthorityPrefix("");
                accessor.setUser(new JwtAuthenticationToken(jwt, converter.convert(jwt)));
            } catch (JwtException exception) {
                throw new AppException(ErrorCode.INVALID_TOKEN);
            }
        } else if (StompCommand.SUBSCRIBE.equals(command) || StompCommand.SEND.equals(command)) {
            if (!(accessor.getUser() instanceof Authentication auth) || !auth.isAuthenticated()) {
                throw new AppException(ErrorCode.UNAUTHENTICATED);
            }
            String destination = accessor.getDestination();
            if (StompCommand.SEND.equals(command)) {
                if (destination == null || !java.util.Set.of("/app/chat.sendMessage", "/app/chat.typing",
                        "/app/chat.addUser", "/app/chat.removeUser").contains(destination)) {
                    throw new AppException(ErrorCode.UNAUTHORIZED);
                }
            } else if (!"/user/queue/errors".equals(destination)) {
                if (destination == null || !destination.matches("/topic/conversation/[^/]+(/typing)?")) {
                    throw new AppException(ErrorCode.UNAUTHORIZED);
                }
                String conversationId = destination.split("/")[3];
                boolean member = conversationRepository.findById(conversationId)
                        .map(conversation -> conversation.getParticipants().stream()
                                .anyMatch(participant -> auth.getName().equals(participant.getUserId())))
                        .orElse(false);
                if (!member) throw new AppException(ErrorCode.UNAUTHORIZED);
            }
        }
        return message;
    }

    @Override
    public Message<?> beforeHandle(Message<?> message, MessageChannel channel, MessageHandler handler) {
        var accessor = MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);
        var context = SecurityContextHolder.createEmptyContext();
        if (accessor != null && accessor.getUser() instanceof Authentication auth) {
            context.setAuthentication(auth);
        }
        SecurityContextHolder.setContext(context);
        return message;
    }

    @Override
    public void afterMessageHandled(Message<?> message, MessageChannel channel, MessageHandler handler, Exception ex) {
        SecurityContextHolder.clearContext();
    }
}
