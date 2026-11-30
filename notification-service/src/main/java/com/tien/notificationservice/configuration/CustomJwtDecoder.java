package com.tien.notificationservice.configuration;

import java.nio.charset.StandardCharsets;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.stereotype.Component;

/** Verifies HS512 signatures, issuer, subject and token timestamps. */
@Component
public class CustomJwtDecoder implements JwtDecoder {
    private final NimbusJwtDecoder delegate;

    public CustomJwtDecoder(@Value("${jwt.signerKey}") String signerKey,
                            @Value("${jwt.issuer:friendify.com}") String issuer) {
        delegate = NimbusJwtDecoder.withSecretKey(
                new SecretKeySpec(signerKey.getBytes(StandardCharsets.UTF_8), "HmacSHA512"))
                .macAlgorithm(MacAlgorithm.HS512).build();
        delegate.setJwtValidator(new org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                new JwtClaimValidator<Object>("exp", value -> value != null),
                new JwtClaimValidator<String>("sub", value -> value != null && !value.isBlank())));
    }

    @Override
    public Jwt decode(String token) throws JwtException {
        return delegate.decode(token);
    }
}
