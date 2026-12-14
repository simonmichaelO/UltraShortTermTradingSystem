// Linux PROCESS TEST FIXTURE ONLY. Independent test directory, not authenticated
// custody, rollback-proof media, Windows storage qualification or production code.
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#include <iomanip>
#include <sstream>
int authority_point=0;
string authority_path=AUTHORITY_ROOT;
void host_die(int point) { if(authority_point==point)std::_Exit(70+point); }
void save_root(const UstsS2RecoveryRoot &r) {
    std::ostringstream out;
    out<<r.valid<<' '<<r.revision<<' '<<std::quoted(r.account_scope)<<' '<<std::quoted(r.environment)<<' '<<r.config_version<<' '
       <<std::quoted(r.snapshot_text)<<' '<<std::quoted(r.history_text)<<' '<<r.pending<<' '<<r.operation<<' '
       <<std::quoted(r.reserved_snapshot)<<' '<<std::quoted(r.reserved_history)<<' '<<r.generation_floor<<' '
       <<r.context_floor<<' '<<r.id_floor<<' '<<r.checkpoint_floor<<' '
       <<std::quoted(r.archive_text)<<' '<<std::quoted(r.reserved_archive)<<' '<<r.archive_floor;
    string bytes=out.str(),part=authority_path+".part";
    int fd=::open(part.c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);
    if(fd<0)throw std::runtime_error("Fixture authority partial already present");
    if(::write(fd,bytes.data(),bytes.size())!=static_cast<ssize_t>(bytes.size())||::fsync(fd)!=0||::close(fd)!=0)
        throw std::runtime_error("Fixture authority write failed");
    std::filesystem::rename(part,authority_path);
    int dir=::open(std::filesystem::path(authority_path).parent_path().c_str(),O_RDONLY|O_DIRECTORY);
    if(dir<0||::fsync(dir)!=0||::close(dir)!=0)throw std::runtime_error("Fixture directory sync failed");
}
bool read_root(UstsS2RecoveryRoot &r) {
    UstsS2InitRecoveryRoot(r);std::ifstream in(authority_path);
    if(!in||std::filesystem::exists(authority_path+".part"))return false;
    in>>r.valid>>r.revision>>std::quoted(r.account_scope)>>std::quoted(r.environment)>>r.config_version
      >>std::quoted(r.snapshot_text)>>std::quoted(r.history_text)>>r.pending>>r.operation
      >>std::quoted(r.reserved_snapshot)>>std::quoted(r.reserved_history)>>r.generation_floor
      >>r.context_floor>>r.id_floor>>r.checkpoint_floor>>std::quoted(r.archive_text)>>std::quoted(r.reserved_archive)>>r.archive_floor;
    return !in.fail()&&UstsS2RecoveryRootValid(r);
}
class HostAuthority : public UstsS2RecoveryAuthority {
    int fd=-1;
public:
    virtual bool Acquire(const string scope,const string env,const long config,string &lease,UstsS2RecoveryRoot &r) {
        lease="";if(fd!=-1)return false;
        fd=::open((authority_path+".lease").c_str(),O_RDWR|O_CREAT,0600);
        if(fd<0||::flock(fd,LOCK_EX|LOCK_NB)!=0)return false;
        if(!read_root(r)||r.account_scope!=scope||r.environment!=env||r.config_version!=config)return false;
        lease="fixture-lease";return true;
    }
    virtual bool Read(const string lease,UstsS2RecoveryRoot &r) {return fd>=0&&lease=="fixture-lease"&&read_root(r);}
    virtual bool Reserve(const string lease,const UstsS2RecoveryRoot &expected,const UstsS2RecoveryRoot &next) {
        UstsS2RecoveryRoot actual;
        if(!Read(lease,actual)||!UstsS2SameRecoveryRoot(actual,expected)||!UstsS2RecoveryRootValid(next))return false;
        save_root(next);host_die(1);return true;
    }
    virtual bool Commit(const string lease,const UstsS2RecoveryRoot &expected,const UstsS2RecoveryRoot &next) {
        UstsS2RecoveryRoot actual;
        if(!Read(lease,actual)||!UstsS2SameRecoveryRoot(actual,expected)||!UstsS2RecoveryRootValid(next))return false;
        save_root(next);host_die(8);return true;
    }
    virtual bool Release(const string lease) {
        if(fd<0||lease!="fixture-lease")return false;
        int old=fd;fd=-1;return ::flock(old,LOCK_UN)==0&&::close(old)==0;
    }
};
