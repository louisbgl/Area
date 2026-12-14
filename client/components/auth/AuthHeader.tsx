import { CardDescription, CardHeader, CardTitle } from '../ui/Card';

type Props = { title: string; description: string };

export default function AuthHeader({ title, description }: Props) {
  return (
    <CardHeader>
      <CardTitle>{title}</CardTitle>
      <CardDescription>{description}</CardDescription>
    </CardHeader>
  );
}
