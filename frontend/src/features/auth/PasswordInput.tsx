import { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { IconButton } from '../../components/ui/IconButton';
import { Input, type InputProps } from '../../components/ui/Input';
import { cn } from '../../lib/utils';

export type PasswordInputProps = Omit<InputProps, 'type'>;

export function PasswordInput({ className, ...rest }: PasswordInputProps) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="auth-password">
      <Input
        {...rest}
        type={visible ? 'text' : 'password'}
        className={cn('auth-password__input', className)}
      />
      <IconButton
        icon={visible ? EyeOff : Eye}
        label={visible ? 'Скрыть пароль' : 'Показать пароль'}
        variant="ghost"
        size="sm"
        className="auth-password__toggle"
        onClick={() => setVisible((current) => !current)}
      />
    </div>
  );
}
