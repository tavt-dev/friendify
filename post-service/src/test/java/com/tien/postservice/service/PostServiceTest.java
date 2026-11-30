package com.tien.postservice.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.*;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import com.tien.postservice.dto.ApiResponse;
import com.tien.postservice.dto.response.*;
import com.tien.postservice.entity.*;
import com.tien.postservice.exception.*;
import com.tien.postservice.mapper.PostMapper;
import com.tien.postservice.repository.*;
import com.tien.postservice.repository.httpclient.*;

@ExtendWith(MockitoExtension.class)
class PostServiceTest {
    @Mock DateTimeFormatter dateTimeFormatter;
    @Mock PostRepository postRepository;
    @Mock PostMapper postMapper;
    @Mock ProfileClient profileClient;
    @Mock SocialClient socialClient;
    @Mock InteractionClient interactionClient;
    @Mock GroupClient groupClient;
    @Mock ImageUploadKafkaService imageUploadKafkaService;
    @Mock org.springframework.kafka.core.KafkaTemplate<String, Object> kafkaTemplate;
    @Mock SavedPostRepository savedPostRepository;
    @Mock SharedPostRepository sharedPostRepository;
    @InjectMocks PostService service;
    @BeforeEach void login() {
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken("owner", "", List.of()));
    }
    @AfterEach void clear() { SecurityContextHolder.clearContext(); }
    private Post post() {
        return Post.builder().id("post").userId("owner").content("Existing content").privacy(PrivacyType.PUBLIC).build();
    }
    @Test void privacyOnlyUpdatePreservesContent() {
        Post post = post();
        when(postRepository.findById("post")).thenReturn(Optional.of(post));
        when(postRepository.save(any())).thenAnswer(invocation -> invocation.getArgument(0));
        when(postMapper.toPostResponse(any())).thenReturn(PostResponse.builder().build());
        when(profileClient.getProfile("owner")).thenReturn(ApiResponse.<UserProfileResponse>builder().build());
        service.updatePostWithUrls("post", null, null, PrivacyType.PRIVATE);
        assertEquals("Existing content", post.getContent());
        assertEquals(PrivacyType.PRIVATE, post.getPrivacy());
    }
    @Test void cannotRemoveBothCaptionAndAllImages() {
        Post post = post(); post.setImageUrls(List.of("https://cdn.example/a.png"));
        when(postRepository.findById("post")).thenReturn(Optional.of(post));
        var error = assertThrows(AppException.class, () -> service.updatePostWithUrls("post", "", List.of(), null));
        assertEquals(ErrorCode.POST_EMPTY, error.getErrorCode());
        verify(postRepository, never()).save(any());
    }
    @Test void nonOwnerCannotUpdatePost() {
        Post post = post(); post.setUserId("other");
        when(postRepository.findById("post")).thenReturn(Optional.of(post));
        var error = assertThrows(AppException.class, () -> service.updatePostWithUrls("post", "Stolen", null, null));
        assertEquals(ErrorCode.POST_NOT_OWNER, error.getErrorCode());
    }
    @Test void failedUploadRemovesIncompleteNewPost() throws Exception {
        when(postRepository.save(any())).thenAnswer(invocation -> { Post value = invocation.getArgument(0); value.setId("post"); return value; });
        when(imageUploadKafkaService.uploadPostImages(anyList(), eq("owner"), eq("post")))
                .thenThrow(new RuntimeException("Upload unavailable"));
        var file = new MockMultipartFile("images", "a.png", "image/png", new byte[]{1});
        var error = assertThrows(AppException.class, () -> service.createPost("caption", List.of(file), PrivacyType.PUBLIC, null));
        assertEquals(ErrorCode.IMAGE_UPLOAD_FAILED, error.getErrorCode());
        verify(postRepository).delete(any(Post.class));
    }
    @Test void privatePostsCannotBeSavedByAnotherUser() {
        Post post = post(); post.setUserId("other"); post.setPrivacy(PrivacyType.PRIVATE);
        when(postRepository.findById("post")).thenReturn(Optional.of(post));
        var error = assertThrows(AppException.class, () -> service.savePost("post"));
        assertEquals(ErrorCode.UNAUTHORIZED, error.getErrorCode());
        verifyNoInteractions(savedPostRepository);
    }
}
