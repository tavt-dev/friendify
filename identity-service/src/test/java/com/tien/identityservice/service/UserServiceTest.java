package com.tien.identityservice.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import java.util.Set;
import com.tien.identityservice.dto.request.UserUpdateRequest;
import com.tien.identityservice.entity.Role;
import com.tien.identityservice.entity.User;
import com.tien.identityservice.mapper.UserMapper;
import com.tien.identityservice.repository.RoleRepository;
import com.tien.identityservice.repository.UserRepository;
import org.junit.jupiter.api.Test;
import org.mapstruct.factory.Mappers;
import org.springframework.security.crypto.password.PasswordEncoder;

class UserServiceTest {
    @Test void emailOnlyUpdatePreservesPasswordAndRoles() {
        var users = mock(UserRepository.class);
        var roles = mock(RoleRepository.class);
        var encoder = mock(PasswordEncoder.class);
        var mapper = Mappers.getMapper(UserMapper.class);
        var user = User.builder().id("user").email("old@example.test").password("hash")
                .isActive(true).roles(Set.of(Role.builder().name("USER").build())).build();
        when(users.findById("user")).thenReturn(Optional.of(user));
        when(users.save(any())).thenAnswer(invocation -> invocation.getArgument(0));
        var service = new UserService(users, mapper, encoder, roles);
        service.updateUser("user", UserUpdateRequest.builder().email("new@example.test").build());
        assertEquals("hash", user.getPassword());
        assertEquals(1, user.getRoles().size());
        assertTrue(user.getIsActive());
        assertEquals("new@example.test", user.getEmail());
        verifyNoInteractions(encoder, roles);
    }
    @Test void adminCanReactivateWithoutChangingCredentials() {
        var users = mock(UserRepository.class);
        var roles = mock(RoleRepository.class);
        var encoder = mock(PasswordEncoder.class);
        var user = User.builder().id("user").password("hash").isActive(false).build();
        when(users.findById("user")).thenReturn(Optional.of(user));
        when(users.save(any())).thenAnswer(invocation -> invocation.getArgument(0));
        var service = new UserService(users, Mappers.getMapper(UserMapper.class), encoder, roles);
        service.updateUser("user", UserUpdateRequest.builder().isActive(true).build());
        assertTrue(user.getIsActive());
        assertEquals("hash", user.getPassword());
    }
}
