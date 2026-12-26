import { useEffect, useState, type FormEvent } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Building2, Send } from 'lucide-react';
import { ApiError, apiClient, getErrorMessage } from '../../api/client';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { Field } from '../../components/ui/Field';
import { Modal } from '../../components/ui/Modal';
import { Textarea } from '../../components/ui/Textarea';
import { useToast } from '../../context/ToastContext';
import type { Booking, Review, ReviewCreateRequest } from '../../types/api';
import { formatDateRange } from '../../lib/format';
import { cn, pluralize } from '../../lib/utils';
import './reviews.css';

const RATING_VALUES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] as const;
const MIN_COMMENT_LENGTH = 10;
const MAX_COMMENT_LENGTH = 2000;

export function reviewRatingLabel(rating: number): string {
  if (rating >= 10) {
    return 'Превосходно';
  }
  if (rating >= 8) {
    return 'Отлично';
  }
  if (rating >= 6) {
    return 'Неплохо';
  }
  if (rating >= 4) {
    return 'Плохо';
  }
  if (rating >= 1) {
    return 'Ужасно';
  }
  return '';
}

function resolveReviewError(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === 'string' && error.detail.trim()) {
      return error.detail;
    }
    if (error.status === 409) {
      return 'Отзыв к этому бронированию уже оставлен.';
    }
    if (error.status === 400) {
      return 'Проверьте оценку и текст отзыва.';
    }
    return getErrorMessage(error);
  }
  return getErrorMessage(error);
}

export interface ReviewModalProps {
  open: boolean;
  booking: Booking | null;
  onClose: () => void;
}

export function ReviewModal({ open, booking, onClose }: ReviewModalProps) {
  const queryClient = useQueryClient();
  const toast = useToast();

  const [rating, setRating] = useState<number | null>(null);
  const [comment, setComment] = useState('');
  const [ratingError, setRatingError] = useState<string | null>(null);
  const [commentError, setCommentError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const bookingId = booking?.id ?? null;

  useEffect(() => {
    if (open) {
      setRating(null);
      setComment('');
      setRatingError(null);
      setCommentError(null);
      setApiError(null);
    }
  }, [open, bookingId]);

  const mutation = useMutation({
    mutationFn: (payload: ReviewCreateRequest) => apiClient.post<Review>('/reviews', payload),
    onSuccess: () => {
      const hotelId = booking?.hotel.id;
      queryClient.invalidateQueries({ queryKey: ['bookings'] });
      if (hotelId !== undefined) {
        queryClient.invalidateQueries({ queryKey: ['hotel', hotelId] });
        queryClient.invalidateQueries({ queryKey: ['reviews', hotelId] });
      }
      toast.success('Спасибо за отзыв!');
      onClose();
    },
    onError: (error) => {
      setApiError(resolveReviewError(error));
    },
  });

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!booking) {
      return;
    }

    const trimmedComment = comment.trim();
    const nextRatingError = rating === null ? 'Выберите оценку от 1 до 10' : null;
    const nextCommentError =
      trimmedComment.length < MIN_COMMENT_LENGTH
        ? `Комментарий должен содержать не менее ${MIN_COMMENT_LENGTH} символов`
        : comment.length > MAX_COMMENT_LENGTH
          ? `Комментарий не должен превышать ${MAX_COMMENT_LENGTH} символов`
          : null;

    setRatingError(nextRatingError);
    setCommentError(nextCommentError);
    setApiError(null);

    if (nextRatingError || nextCommentError || rating === null) {
      return;
    }

    mutation.mutate({
      booking_id: booking.id,
      rating,
      comment: trimmedComment,
    });
  };

  return (
    <Modal
      open={open && Boolean(booking)}
      onClose={mutation.isPending ? () => undefined : onClose}
      title="Оставьте отзыв"
      description="Поделитесь впечатлениями о проживании — это поможет другим гостям."
      size="md"
      className="review-modal"
    >
      {booking && (
        <form className="review-form" onSubmit={handleSubmit} noValidate>
          <div className="review-form__booking">
            <span className="review-form__booking-icon" aria-hidden="true">
              <Building2 size={20} />
            </span>
            <div className="review-form__booking-info">
              <p className="review-form__hotel">{booking.hotel.name}</p>
              <p className="review-form__dates">
                {booking.hotel.city} · {formatDateRange(booking.check_in, booking.check_out)} ·{' '}
                {booking.nights} {pluralize(booking.nights, ['ночь', 'ночи', 'ночей'])}
              </p>
            </div>
          </div>

          {apiError && (
            <Alert variant="error" role="alert">
              {apiError}
            </Alert>
          )}

          <fieldset className="review-rating">
            <legend className="field__label">
              Оценка (1–10)
              <span className="field__required" aria-hidden="true">
                *
              </span>
            </legend>
            <div className="review-rating__scale" role="radiogroup" aria-label="Оценка от 1 до 10">
              {RATING_VALUES.map((value) => (
                <label
                  key={value}
                  className={cn(
                    'review-rating__item',
                    rating === value && 'review-rating__item--active',
                  )}
                >
                  <input
                    type="radio"
                    name="review-rating"
                    value={value}
                    className="review-rating__input"
                    checked={rating === value}
                    aria-label={`Оценка ${value}`}
                    onChange={() => {
                      setRating(value);
                      setRatingError(null);
                      if (apiError) {
                        setApiError(null);
                      }
                    }}
                  />
                  <span className="review-rating__value" aria-hidden="true">
                    {value}
                  </span>
                </label>
              ))}
            </div>
            <p className="review-rating__summary" aria-live="polite">
              {rating === null
                ? 'Нажмите на число, чтобы поставить оценку'
                : `${rating} из 10 — ${reviewRatingLabel(rating)}`}
            </p>
            {ratingError && (
              <p className="field__error" role="alert">
                {ratingError}
              </p>
            )}
          </fieldset>

          <div className="review-form__comment">
            <Field label="Комментарий" error={commentError} required>
              <Textarea
                name="comment"
                rows={5}
                maxLength={MAX_COMMENT_LENGTH}
                placeholder="Расскажите, как прошла поездка: что понравилось, что можно улучшить"
                value={comment}
                onChange={(event) => {
                  setComment(event.target.value);
                  if (commentError) {
                    setCommentError(null);
                  }
                  if (apiError) {
                    setApiError(null);
                  }
                }}
              />
            </Field>
            <p className="review-form__counter" aria-live="polite">
              {comment.length} / {MAX_COMMENT_LENGTH}
            </p>
          </div>

          <div className="review-form__actions">
            <Button
              variant="secondary"
              onClick={onClose}
              disabled={mutation.isPending}
            >
              Отмена
            </Button>
            <Button
              type="submit"
              variant="primary"
              icon={Send}
              loading={mutation.isPending}
            >
              Отправить отзыв
            </Button>
          </div>
        </form>
      )}
    </Modal>
  );
}
