package com.tien.fileservice.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Map;
import com.cloudinary.Cloudinary;
import com.tien.fileservice.exception.AppException;
import com.tien.fileservice.exception.ErrorCode;
import com.tien.fileservice.mapper.ImageMapper;
import com.tien.fileservice.repository.ImageRepository;
import com.tien.sharedcontacts.media.entity.ImageType;
import org.junit.jupiter.api.Test;
import org.mapstruct.factory.Mappers;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.mock.web.MockMultipartFile;

class ImageServiceTest {
    private final Cloudinary cloud = mock(Cloudinary.class, RETURNS_DEEP_STUBS);
    private final ImageRepository images = mock(ImageRepository.class);
    private final ImageService service = new ImageService(cloud, images, Mappers.getMapper(ImageMapper.class), mock(KafkaTemplate.class));
    private MockMultipartFile image() { return new MockMultipartFile("file", "image.png", "image/png", new byte[]{1, 2, 3}); }

    @Test void mapsCloudinarySecureUrlAndPersistsMetadata() throws Exception {
        when(cloud.uploader().upload(any(byte[].class), anyMap())).thenReturn(Map.of(
                "public_id", "images/test", "secure_url", "https://cdn.example/test.png", "format", "png",
                "width", 10, "height", 20, "version", 123L));
        when(images.save(any())).thenAnswer(invocation -> invocation.getArgument(0));
        var response = service.uploadImage(image(), ImageType.POST_IMAGE, "owner", "post");
        assertEquals("https://cdn.example/test.png", response.getSecureUrl());
        assertEquals(123L, response.getVersion());
        verify(images).save(argThat(value -> "owner".equals(value.getOwnerId()) && "post".equals(value.getPostId())));
    }
    @Test void rejectsEmptyFile() {
        var error = assertThrows(AppException.class, () -> service.uploadImage(
                new MockMultipartFile("file", new byte[0]), ImageType.AVATAR, "owner", null));
        assertEquals(ErrorCode.FILE_EMPTY, error.getErrorCode());
    }
    @Test void rejectsUnsupportedFileType() {
        var file = new MockMultipartFile("file", "file.pdf", "application/pdf", new byte[]{1});
        var error = assertThrows(AppException.class, () -> service.uploadImage(file, ImageType.AVATAR, "owner", null));
        assertEquals(ErrorCode.FILE_TYPE_NOT_ALLOWED, error.getErrorCode());
    }
    @Test void postImagesRequirePostId() {
        var error = assertThrows(AppException.class, () -> service.uploadImage(image(), ImageType.POST_IMAGE, "owner", null));
        assertEquals(ErrorCode.POST_ID_REQUIRED, error.getErrorCode());
    }
    @Test void uploadRequiresOwner() {
        var error = assertThrows(AppException.class, () -> service.uploadImage(image(), ImageType.AVATAR, "", null));
        assertEquals(ErrorCode.OWNER_ID_REQUIRED, error.getErrorCode());
    }
    @Test void providerFailureIsReportedWithoutSaving() throws Exception {
        when(cloud.uploader().upload(any(byte[].class), anyMap())).thenThrow(new RuntimeException("Provider unavailable"));
        var error = assertThrows(AppException.class, () -> service.uploadImage(image(), ImageType.AVATAR, "owner", null));
        assertEquals(ErrorCode.CLOUDINARY_UPLOAD_FAILED, error.getErrorCode());
        verifyNoInteractions(images);
    }
}
