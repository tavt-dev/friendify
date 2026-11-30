package com.tien.apigateway.configuration;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tien.apigateway.dto.ApiResponse;
import com.tien.apigateway.dto.response.IntrospectResponse;
import com.tien.apigateway.service.IdentityService;
import org.junit.jupiter.api.Test;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.test.util.ReflectionTestUtils;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class AuthenticationFilterTest {
    private final IdentityService identity = mock(IdentityService.class);
    private final AuthenticationFilter filter = new AuthenticationFilter(identity, new ObjectMapper());
    private final GatewayFilterChain chain = mock(GatewayFilterChain.class);
    private MockServerWebExchange request(String path) {
        ReflectionTestUtils.setField(filter, "apiPrefix", "/api/v1");
        return MockServerWebExchange.from(MockServerHttpRequest.get(path).header("Authorization", "Bearer token"));
    }
    @Test void downstreamFailureIsNotReportedAsInvalidLogin() {
        var exchange = request("/api/v1/post/feed");
        when(identity.introspect("token")).thenReturn(Mono.just(ApiResponse.<IntrospectResponse>builder()
                .result(IntrospectResponse.builder().valid(true).build()).build()));
        when(chain.filter(exchange)).thenReturn(Mono.error(new IllegalStateException("Downstream unavailable")));
        StepVerifier.create(filter.filter(exchange, chain)).expectErrorMessage("Downstream unavailable").verify();
        assertNotEquals(HttpStatus.UNAUTHORIZED, exchange.getResponse().getStatusCode());
    }
    @Test void invalidTokenReturns401() {
        var exchange = request("/api/v1/post/feed");
        when(identity.introspect("token")).thenReturn(Mono.empty());
        filter.filter(exchange, chain).block();
        assertEquals(HttpStatus.UNAUTHORIZED, exchange.getResponse().getStatusCode());
        verifyNoInteractions(chain);
    }
    @Test void internalEndpointsAreBlockedAtGateway() {
        var exchange = request("/api/v1/profile/internal/users");
        filter.filter(exchange, chain).block();
        assertEquals(HttpStatus.FORBIDDEN, exchange.getResponse().getStatusCode());
        verifyNoInteractions(identity, chain);
    }
}
