package com.tien.interactionservice.listener;

import com.tien.sharedcontacts.post.PostEvent;
import org.springframework.transaction.annotation.Transactional;
import com.tien.interactionservice.repository.CommentRepository;
import com.tien.interactionservice.repository.LikeRepository;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class PostEventListener {
    CommentRepository commentRepository;
    LikeRepository likeRepository;

    @Transactional
    @KafkaListener(topics = "post.events", groupId = "interaction-service-group")
    public void handlePostEvent(PostEvent event) {
        log.info("Received post event: {}", event);

        if (event == null || event.postId() == null) {
            log.error("Invalid post event received");
            return;
        }

        try {
            if ("DELETED".equals(event.eventType())) {
                // Delete all comments and likes for this post
                likeRepository.deleteByPostId(event.postId());
                commentRepository.deleteByPostId(event.postId());
                log.info("Deleted all comments and likes for postId: {}", event.postId());
            }
        } catch (Exception e) {
            log.error("Error handling post event: {}", e.getMessage(), e);
            throw e;
        }
    }
}

