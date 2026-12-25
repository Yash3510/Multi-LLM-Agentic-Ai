import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { FieldError } from '$lib/data/errors';
import SignInForm from './SignInForm.svelte';

const fill = async (field: HTMLElement, value: string) =>
  fireEvent.input(field, { target: { value } });

describe('SignInForm', () => {
  afterEach(() => vi.restoreAllMocks());

  it('focuses the email field once laid out, but not over a field the person went to first', () => {
    // A route's view transition holds frames back, so the first frame can come after the person,
    // or a browser test, has moved on to the password and begun typing.
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((frame) => {
      frames.push(frame);
      return frames.length;
    });
    const first = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit: vi.fn() },
    });
    for (const frame of frames.splice(0)) frame(0);
    expect(document.activeElement).toBe(first.getByLabelText('Email'));
    first.unmount();

    const { getByLabelText } = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit: vi.fn() },
    });
    getByLabelText('Password').focus();
    for (const frame of frames.splice(0)) frame(0);
    expect(document.activeElement).toBe(getByLabelText('Password'));
  });

  it('focuses the name field on switching to a new account, though the switch kept focus', async () => {
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((frame) => {
      frames.push(frame);
      return frames.length;
    });
    const props = { mode: 'sign-in' as const, product: '4CE', onsubmit: vi.fn(), canSignUp: true };
    const { getByRole, getByLabelText, rerender } = render(SignInForm, { props });
    for (const frame of frames.splice(0)) frame(0);
    // A click focuses the button in Chrome, and the button stays as the form changes around it.
    getByRole('button', { name: 'Create an account' }).focus();
    await rerender({ ...props, mode: 'sign-up' });
    for (const frame of frames.splice(0)) frame(0);
    expect(document.activeElement).toBe(getByLabelText('Name'));
  });

  it('names the missing field instead of submitting', async () => {
    const onsubmit = vi.fn();
    const { getByRole, getByLabelText } = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit },
    });
    await fireEvent.click(getByRole('button', { name: 'Sign in' }));
    expect(getByRole('alert').textContent).toContain('Enter your email.');
    await fill(getByLabelText('Email'), 'asha@example.org');
    await fireEvent.click(getByRole('button', { name: 'Sign in' }));
    expect(getByRole('alert').textContent).toContain('Enter your password.');
    expect(onsubmit).not.toHaveBeenCalled();
  });

  it('hands the values to the caller and never submits to a URL', async () => {
    const onsubmit = vi.fn().mockResolvedValue(undefined);
    const { getByRole, getByLabelText, container } = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit },
    });
    const form = container.querySelector('form')!;
    expect(form.getAttribute('action')).toBeNull();
    expect(form.getAttribute('method')).toBeNull();
    await fill(getByLabelText('Email'), 'asha@example.org');
    await fill(getByLabelText('Password'), 'secret-123');
    await fireEvent.click(getByRole('button', { name: 'Sign in' }));
    expect(onsubmit).toHaveBeenCalledWith({
      name: '',
      email: 'asha@example.org',
      password: 'secret-123',
    });
    expect(window.location.href).not.toContain('secret-123');
  });

  it('shows the server message when sign-in fails, cleared on typing', async () => {
    const onsubmit = vi.fn().mockRejectedValue(new Error("That email and password don't match."));
    const { getByRole, getByLabelText, queryByRole } = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit },
    });
    await fill(getByLabelText('Email'), 'asha@example.org');
    await fill(getByLabelText('Password'), 'wrong');
    await fireEvent.click(getByRole('button', { name: 'Sign in' }));
    expect((await vi.waitFor(() => getByRole('alert'))).textContent).toContain("don't match");
    await fill(getByLabelText('Password'), 'wrong2');
    expect(queryByRole('alert')).toBeNull();
  });

  it('drops the last message when the link switches forms', async () => {
    const onsubmit = vi.fn().mockRejectedValue(new Error("That email and password don't match."));
    const { getByRole, getByLabelText, queryByRole } = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit, canSignUp: true },
    });
    await fill(getByLabelText('Email'), 'asha@example.org');
    await fill(getByLabelText('Password'), 'wrong');
    await fireEvent.click(getByRole('button', { name: 'Sign in' }));
    await vi.waitFor(() => getByRole('alert'));
    await fireEvent.click(getByRole('button', { name: 'Create an account' }));
    expect(queryByRole('alert')).toBeNull();
    expect(getByLabelText('Password').getAttribute('aria-invalid')).not.toBe('true');
  });

  it('shows and hides the password, and notes Caps Lock', async () => {
    const { getByRole, getByLabelText, getByText } = render(SignInForm, {
      props: { mode: 'sign-in', product: '4CE', onsubmit: vi.fn() },
    });
    const password = getByLabelText('Password') as HTMLInputElement;
    expect(password.type).toBe('password');
    await fireEvent.click(getByRole('button', { name: 'Show password' }));
    expect(password.type).toBe('text');
    const note = getByText('Caps Lock is on').closest('.note')!;
    expect(note.hasAttribute('data-open')).toBe(false);
    await fireEvent.keyDown(password, { key: 'A', modifierCapsLock: true });
    expect(note.hasAttribute('data-open')).toBe(true);
  });

  it('asks for a name and makes the admin in first-account mode', () => {
    const { getByRole, getByLabelText } = render(SignInForm, {
      props: { mode: 'first-account', product: '4CE', onsubmit: vi.fn() },
    });
    expect(getByRole('heading', { name: 'Get started with 4CE' })).toBeTruthy();
    expect(getByLabelText('Name')).toBeTruthy();
    expect(getByRole('button', { name: 'Create admin account' })).toBeTruthy();
  });

  it('asks for the setup code in first-account mode only, and names it when blank', async () => {
    const onsubmit = vi.fn();
    const props = { mode: 'sign-up' as const, product: '4CE', onsubmit };
    const { getByRole, getByLabelText, queryByLabelText, rerender } = render(SignInForm, { props });
    expect(queryByLabelText('Setup code')).toBeNull();
    await rerender({ ...props, mode: 'first-account' });
    await fill(getByLabelText('Name'), 'Ada Lovelace');
    await fill(getByLabelText('Email'), 'ada@example.com');
    await fill(getByLabelText('Password'), 'secret-123');
    await fill(getByLabelText('Setup code'), '  ');
    await fireEvent.click(getByRole('button', { name: 'Create admin account' }));
    expect(getByRole('alert').textContent).toContain('Enter the setup code.');
    expect(getByLabelText('Setup code').getAttribute('aria-invalid')).toBe('true');
    expect(onsubmit).not.toHaveBeenCalled();
  });

  it('hands the setup code on with the first account', async () => {
    const onsubmit = vi.fn().mockResolvedValue(undefined);
    const { getByRole, getByLabelText } = render(SignInForm, {
      props: { mode: 'first-account', product: '4CE', onsubmit },
    });
    await fill(getByLabelText('Setup code'), ' 7Q4M-0K2D-9XHT-B3VN ');
    await fill(getByLabelText('Name'), 'Ada Lovelace');
    await fill(getByLabelText('Email'), 'ada@example.com');
    await fill(getByLabelText('Password'), 'secret-123');
    await fireEvent.click(getByRole('button', { name: 'Create admin account' }));
    expect(onsubmit).toHaveBeenCalledWith({
      code: '7Q4M-0K2D-9XHT-B3VN',
      name: 'Ada Lovelace',
      email: 'ada@example.com',
      password: 'secret-123',
    });
  });

  it.each([
    ['code', 'Setup code'],
    ['name', 'Name'],
    ['email', 'Email'],
    ['nothing on the form', 'Password'],
  ])('marks the field a refusal is about (%s)', async (field, label) => {
    const onsubmit = vi.fn().mockRejectedValue(new FieldError(field, 'Refused.'));
    const { getByRole, getByLabelText } = render(SignInForm, {
      props: { mode: 'first-account', product: '4CE', onsubmit },
    });
    for (const name of ['Setup code', 'Name', 'Email', 'Password'])
      await fill(getByLabelText(name), 'ada@example.com');
    await fireEvent.click(getByRole('button', { name: 'Create admin account' }));
    await vi.waitFor(() => getByRole('alert'));
    expect(getByLabelText(label).getAttribute('aria-invalid')).toBe('true');
  });
});
