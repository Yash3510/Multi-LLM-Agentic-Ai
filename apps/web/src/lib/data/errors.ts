/** A refusal that belongs to one field of a form, named by `field`, so a screen can show it there. */
export class FieldError extends Error {
  field: string;

  constructor(field: string, message: string) {
    super(message);
    this.name = 'FieldError';
    this.field = field;
  }
}
