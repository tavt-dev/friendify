package com.tien.interactionservice.configuration;

import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;

class JwtAuthenticationEntryPointTest {
    @Test void returnsStructuredUtf8JsonForInvalidTokens() throws Exception {
        var response = new MockHttpServletResponse();
        new JwtAuthenticationEntryPoint().commence(new MockHttpServletRequest(), response,
                new BadCredentialsException("Invalid token"));
        assertEquals(401, response.getStatus());
        assertEquals("UTF-8", response.getCharacterEncoding());
        var body = new ObjectMapper().readTree(response.getContentAsString());
        assertTrue(body.get("code").asInt() > 0);
        assertFalse(body.get("message").asText().isBlank());
    }
}
