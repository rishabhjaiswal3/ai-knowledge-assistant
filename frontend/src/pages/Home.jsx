import { memo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getHealth } from '../api/health';

const Home = () => {

    const {data, isPending, isError, error} = useQuery({
        queryKey: ['health'],
        queryFn: getHealth,
    });

  return (
    <div>
      <h2>Home</h2>
      {isPending && <p>Loading...</p>}
      {isError && <p>Error: {error.message}</p>}
      {data && <p>Health: {JSON.stringify(data)}</p>}
    </div>
  );
};

export default memo(Home);