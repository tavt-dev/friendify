package com.tien.notificationservice.configuration;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Date;
import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.*;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.JwtException;

class CustomJwtDecoderTest {
    private final String key = "friendify-test-signing-key-0123456789abcdefghijklmnopqrstuvwxyz-ABCDEF";
    private final CustomJwtDecoder decoder = new CustomJwtDecoder(key, "friendify.com");

    private String token(String secret, String issuer, Date expiry, String subject) throws Exception {
        var claims = new JWTClaimsSet.Builder().subject(subject).issuer(issuer)
                .issueTime(Date.from(Instant.now().minusSeconds(7200))).expirationTime(expiry).build();
        var jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.HS512), claims);
        jwt.sign(new MACSigner(secret));
        return jwt.serialize();
    }

    @Test void acceptsValidSignedToken() throws Exception {
        assertEquals("user-1", decoder.decode(token(key, "friendify.com",
                Date.from(Instant.now().plusSeconds(3600)), "user-1")).getSubject());
    }
    @Test void rejectsForgedSignature() throws Exception {
        String forged = token("different-test-signing-key-0123456789abcdefghijklmnopqrstuvwxyz-ABCDEF", "friendify.com",
                Date.from(Instant.now().plusSeconds(3600)), "user-1");
        assertThrows(JwtException.class, () -> decoder.decode(forged));
    }
    @Test void rejectsExpiredToken() throws Exception {
        String expired = token(key, "friendify.com", Date.from(Instant.now().minusSeconds(3600)), "user-1");
        assertThrows(JwtException.class, () -> decoder.decode(expired));
    }
    @Test void rejectsWrongIssuer() throws Exception {
        String wrong = token(key, "another-app", Date.from(Instant.now().plusSeconds(3600)), "user-1");
        assertThrows(JwtException.class, () -> decoder.decode(wrong));
    }
    @Test void rejectsMissingExpiration() throws Exception {
        String missing = token(key, "friendify.com", null, "user-1");
        assertThrows(JwtException.class, () -> decoder.decode(missing));
    }
    @Test void rejectsMissingSubject() throws Exception {
        String missing = token(key, "friendify.com", Date.from(Instant.now().plusSeconds(3600)), null);
        assertThrows(JwtException.class, () -> decoder.decode(missing));
    }
}
